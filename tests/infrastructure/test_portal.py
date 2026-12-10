from fakes import FakeChatModel, FakeEmbedder, FakeKnowledgeBase, FakeTools
from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider

from agent.infrastructure.api.portal import build_portal_router
from agent.infrastructure.api.routes import current_trace_id
from agent.infrastructure.api.trace_store import RecentSpans
from agent.infrastructure.bootstrap import create_app
from agent.infrastructure.config.settings import FoundrySettings, Settings


def make_client(**settings) -> TestClient:
    settings = Settings(_env_file=None, domain="loans", foundry=FoundrySettings(_env_file=None, auth_provider="api_key"),
                        **settings)
    app = create_app(chat_model=FakeChatModel(), settings=settings, embedder=FakeEmbedder(),
                     knowledge_base=FakeKnowledgeBase(), tools=FakeTools([]))
    return TestClient(app)


def test_portal_serves_the_page():
    response = make_client().get("/portal")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "/chat/stream" in response.text and "/chat/actions" in response.text


def test_root_redirects_to_the_portal():
    response = make_client().get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/portal"


def test_portal_config_has_domain_and_trace_link():
    url = "https://portal.azure.com/#trace/{trace_id}"
    assert make_client(portal_trace_url=url).get("/portal/config").json() == {"domain": "loans", "trace_url": url}


def test_chat_response_carries_the_trace_id_field():
    # None sin telemetría; con un TracerProvider activo (otro test lo instala para todo el proceso), 32 hex
    trace_id = make_client().post("/chat", json={"message": "Hola"}).json()["trace_id"]
    assert trace_id is None or (len(trace_id) == 32 and int(trace_id, 16) > 0)


def test_current_trace_id_is_the_operation_id_of_the_span():
    tracer = TracerProvider().get_tracer(__name__)
    with tracer.start_as_current_span("request") as span:
        trace_id = current_trace_id()
    assert trace_id == format(span.get_span_context().trace_id, "032x")
    assert len(trace_id) == 32


def test_recent_spans_keeps_each_trace_in_order():
    spans = RecentSpans(max_traces=2)
    provider = TracerProvider()
    provider.add_span_processor(spans)
    tracer = provider.get_tracer(__name__)
    with tracer.start_as_current_span("chat.turn") as turn:
        turn.set_attribute("gen_ai.usage.input_tokens", 120)
        with tracer.start_as_current_span("tool simulate_installment"):
            pass
    trace_id = format(turn.get_span_context().trace_id, "032x")

    got = spans.get(trace_id)

    assert [span["name"] for span in got] == ["chat.turn", "tool simulate_installment"]
    assert got[0]["start_ms"] == 0 and got[0]["parent_id"] is None and got[0]["kind"] == "internal"
    assert got[1]["parent_id"] == got[0]["span_id"]
    assert got[0]["attributes"]["gen_ai.usage.input_tokens"] == 120
    assert spans.get("0" * 32) == []


def test_recent_spans_forgets_the_oldest_traces():
    spans = RecentSpans(max_traces=1)
    provider = TracerProvider()
    provider.add_span_processor(spans)
    tracer = provider.get_tracer(__name__)
    with tracer.start_as_current_span("primero") as first:
        pass
    with tracer.start_as_current_span("segundo"):
        pass
    assert spans.get(format(first.get_span_context().trace_id, "032x")) == []


def test_portal_traces_endpoint_returns_the_spans():
    spans = RecentSpans()
    provider = TracerProvider()
    provider.add_span_processor(spans)
    with provider.get_tracer(__name__).start_as_current_span("chat.turn") as turn:
        pass
    trace_id = format(turn.get_span_context().trace_id, "032x")
    app = FastAPI()
    app.include_router(build_portal_router(Settings(_env_file=None), spans))

    body = TestClient(app).get(f"/portal/traces/{trace_id}").json()

    assert body["trace_id"] == trace_id
    assert [span["name"] for span in body["spans"]] == ["chat.turn"]
