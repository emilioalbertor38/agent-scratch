"""Portal: las últimas trazas del agente en memoria, para dibujarlas sin consultar App Insights.

Es un SpanProcessor más: recibe los mismos spans que se exportan a App Insights (chat.turn, guardrail.*, tool …, las
dependencias HTTP), que por diseño no llevan el texto de la conversación ni datos del cliente.
"""

from collections import OrderedDict
from threading import Lock

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor, TracerProvider

MAX_TRACES = 200  # las más recientes; el resto vive en App Insights
MAX_VALUE_CHARS = 200


class RecentSpans(SpanProcessor):
    def __init__(self, max_traces: int = MAX_TRACES) -> None:
        self._traces: OrderedDict[str, list[dict]] = OrderedDict()
        self._max_traces = max_traces
        self._lock = Lock()

    def on_end(self, span: ReadableSpan) -> None:
        context = span.get_span_context()
        item = {
            "name": span.name,
            "span_id": format(context.span_id, "016x"),
            "parent_id": format(span.parent.span_id, "016x") if span.parent else None,
            "start_ns": span.start_time or 0,
            "end_ns": span.end_time or span.start_time or 0,
            "status": span.status.status_code.name.lower(),
            "kind": span.kind.name.lower(),  # server: el pedido HTTP; client: una dependencia (modelo, búsqueda, MCP)
            "attributes": {key: _plain(value) for key, value in (span.attributes or {}).items()},
        }
        trace_id = format(context.trace_id, "032x")
        with self._lock:
            self._traces.setdefault(trace_id, []).append(item)
            self._traces.move_to_end(trace_id)
            while len(self._traces) > self._max_traces:
                self._traces.popitem(last=False)

    def get(self, trace_id: str) -> list[dict]:
        """Los spans de una traza en orden de inicio, con el tiempo en ms desde el primero."""
        with self._lock:
            items = list(self._traces.get(trace_id, []))
        if not items:
            return []
        # por ns: al redondear a ms, padre e hijo pueden empatar; y en Windows el reloj es grueso y empatan hasta en ns,
        # así que a igual inicio va primero el de menor profundidad (el padre antes que el hijo)
        parents = {item["span_id"]: item["parent_id"] for item in items}

        def depth(item: dict) -> int:
            level, parent = 0, item["parent_id"]
            while parent in parents and level < len(parents):
                level, parent = level + 1, parents[parent]
            return level

        items.sort(key=lambda item: (item["start_ns"], depth(item)))
        origin = items[0]["start_ns"]
        return [
            {
                "name": item["name"],
                "span_id": item["span_id"],
                "parent_id": item["parent_id"],
                "start_ms": round((item["start_ns"] - origin) / 1e6, 1),
                "duration_ms": round((item["end_ns"] - item["start_ns"]) / 1e6, 1),
                "status": item["status"],
                "kind": item["kind"],
                "attributes": item["attributes"],
            }
            for item in items
        ]

    def shutdown(self) -> None:
        pass

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True


def _plain(value: object) -> str | int | float | bool:
    if isinstance(value, bool | int | float):
        return value
    text = ",".join(map(str, value)) if isinstance(value, tuple | list) else str(value)
    return text[:MAX_VALUE_CHARS]


def install(store: RecentSpans) -> None:
    """Engancha el store al proveedor de trazas. Sin App Insights, crea uno solo para el portal (no exporta nada)."""
    provider = trace.get_tracer_provider()
    if not isinstance(provider, TracerProvider):
        provider = TracerProvider()
        trace.set_tracer_provider(provider)
    provider.add_span_processor(store)
