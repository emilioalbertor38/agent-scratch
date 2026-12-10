"""Portal web del agente: una página para conversar, aprobar acciones sensibles y ver la traza de cada turno.

Solo usa la API pública (/chat/stream, /chat/actions, /health): el portal no conoce el dominio ni la infraestructura.
"""

from functools import cache
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse

from agent.infrastructure.api.trace_store import RecentSpans
from agent.infrastructure.config.settings import Settings

PAGE = Path(__file__).with_name("web") / "portal.html"


@cache
def _page() -> str:
    return PAGE.read_text(encoding="utf-8")


def build_portal_router(settings: Settings, spans: RecentSpans | None = None) -> APIRouter:
    router = APIRouter(include_in_schema=False)

    @router.get("/")
    def root() -> RedirectResponse:
        return RedirectResponse("/portal")

    @router.get("/portal")
    def portal() -> HTMLResponse:
        return HTMLResponse(_page())

    @router.get("/portal/config")
    def portal_config() -> dict[str, str]:
        """Lo que la página necesita saber del despliegue: el dominio y cómo enlazar una traza en App Insights."""
        return {"domain": settings.domain, "trace_url": settings.portal_trace_url}

    @router.get("/portal/traces/{trace_id}")
    def portal_trace(trace_id: str) -> dict:
        """Los spans de un turno reciente, los mismos que van a App Insights. Vacío si ya no está en memoria."""
        return {"trace_id": trace_id, "spans": spans.get(trace_id) if spans else []}

    return router
