"""
Ek-Chuah MCP -- MCP-AEC (lector C3 del Archivo Epistemico en la nube)

Servidor MCP read-only (Streamable HTTP) que sirve graph_aec: cualquier IA lee
la via epistemica autonoma, y por I3 cada lectura trae su porque.

4 tools (TODAS read-only -- no hay write path; aportar va por Estratega fuera de aqui):
  - aec_search        : "ya investigue X?" indice anti-re-investigacion (embeddings + ILIKE)
  - aec_get_via       : una afirmacion + su via ascendente completa (I3)
  - aec_resolve       : un referente -> su cadena de versiones (I4) + que se afirmo
  - aec_get_necesidad : traza descendente -- que trajo una indagacion y que sobrevivio

5a tool aec_divergencia DIFERIDA (LECTOR_C3 §8): activar cuando haya inferidor real
Y >=1 huella con lecturas multiples. Hoy no hay insumo.

Membrana (DISENO §2, honrada en el lector):
  - no escribe (read-only por construccion + get_readonly_session)
  - no baja URLs (sin web; la url es metadato forense)
  - no sirve nivel 1 (devuelve content_hash, nunca bytes del snapshot)

Camino B (Guardian 2026-06-27): graph_aec es proyeccion regenerable del log
replicado (aec_log). Reconstruccion: projection_build.py (CLI o boot).

Uso:
  python server.py
  DATABASE_URL=postgresql://... AEC_API_KEY=... python server.py
  AEC_REBUILD_ON_BOOT=1 python server.py   # reconstruye graph_aec de aec_log al arrancar
"""
import hmac
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from db import get_engine, dispose_engine
from queries import aec_search, aec_get_via, aec_resolve, aec_get_necesidad

MCP_PORT = int(os.environ.get("MCP_PORT", os.environ.get("PORT", "8000")))
MCP_HOST = os.environ.get("MCP_HOST", "0.0.0.0")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger("ek_chuah_mcp")


@asynccontextmanager
async def app_lifespan(server):
    engine = get_engine()
    if os.environ.get("AEC_REBUILD_ON_BOOT") == "1":
        # camino B: la proyeccion es regenerable del log replicado.
        # Fail-safe: el boot-rebuild NUNCA debe tumbar el lector ni borrar vectores que no
        # puede reponer. Si falla (p.ej. AEC_API_KEY inactiva -> rebuild_projection aborta
        # ANTES de truncar), se loguea fuerte y se sigue sirviendo la proyeccion existente
        # intacta (degradacion limpia) en vez de flapear por healthcheck. En operacion normal
        # (camino B realineado) los vectores los pone 'ingesta --nube', no este arranque:
        # el boot-rebuild es solo bootstrap/reparacion y exige rol con escritura (no el rol
        # read-only del lector). Dejarlo en '1' en el servicio lector es riesgo de membrana.
        from projection_build import ensure_schema, rebuild_projection
        try:
            ensure_schema(engine)
            rebuild_projection(engine, with_embeddings=True)
            logger.info("graph_aec reconstruido de aec_log al arrancar")
        except Exception:
            logger.exception(
                "AEC_REBUILD_ON_BOOT=1 fallo: se sirve la proyeccion EXISTENTE sin "
                "reconstruir (no se trunco nada). Revisa AEC_API_KEY / salud de Gemini.")
    yield {"engine": engine}
    dispose_engine()


mcp = FastMCP("ek_chuah_mcp", lifespan=app_lifespan)


_RO = {"title": "", "readOnlyHint": True, "destructiveHint": False,
       "idempotentHint": True, "openWorldHint": False}


def _ann(title: str) -> dict:
    a = dict(_RO)
    a["title"] = title
    return a


# ════════════════════════════════════════════════════════════════
# TOOL 1: aec_search
# ════════════════════════════════════════════════════════════════

class SearchInput(BaseModel):
    """Parametros para el indice anti-re-investigacion."""
    query: str = Field(..., description="Tema o pregunta: '?ya investigue X?'",
                       min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=50)
    format: str = Field(default="json", description="'json' | 'markdown'")
    include_superadas: bool = Field(
        default=False,
        description="incluir afirmaciones superadas/retractadas (default: solo vigentes)")


@mcp.tool(name="aec_search", annotations=_ann("AEC Search (anti-re-investigation index)"))
def t_aec_search(params: SearchInput) -> str:
    """Busca en el AEC si una pregunta ya fue investigada (indice anti-re-investigacion).

    Usa embeddings (pgvector) con fallback ILIKE. Cada hit trae un STUB de via
    (la necesidad de la que nacio + el pin de version al que esta anclado) --
    NUNCA un dato pelon (I3). Expande la via completa con aec_get_via(af_id).
    """
    return json.dumps(aec_search(params.query, params.limit, params.include_superadas),
                      ensure_ascii=False, indent=2, default=str)


# ════════════════════════════════════════════════════════════════
# TOOL 2: aec_get_via
# ════════════════════════════════════════════════════════════════

class GetViaInput(BaseModel):
    """Parametros para expandir la via completa de una afirmacion."""
    af_id: str = Field(..., description="id de la afirmacion (de aec_search)", min_length=1)


@mcp.tool(name="aec_get_via", annotations=_ann("AEC Get Via (epistemic chain, I3)"))
def t_aec_get_via(params: GetViaInput) -> str:
    """Devuelve una afirmacion con su VIA ASCENDENTE completa (I3 -- leer trae el porque).

    Cadena: afirmacion -> inferencia(firmada) -> version(content_hash) ->
    consulta -> necesidad(gatillo). Es el candado de diseno: nunca un dato sin
    su porque. No entrega bytes de nivel 1, solo el content_hash de la version.
    """
    data = aec_get_via(params.af_id)
    if data is None:
        return json.dumps({"error": f"afirmacion no encontrada: '{params.af_id}'"},
                          ensure_ascii=False)
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


# ════════════════════════════════════════════════════════════════
# TOOL 3: aec_resolve
# ════════════════════════════════════════════════════════════════

class ResolveInput(BaseModel):
    """Parametros para resolver un referente (D-ver-1)."""
    locator: str = Field(..., description="URL cruda | referente_id | content_hash",
                         min_length=1)


@mcp.tool(name="aec_resolve", annotations=_ann("AEC Resolve (version chain, I4)"))
def t_aec_resolve(params: ResolveInput) -> str:
    """Resuelve un referente a su cadena de versiones (I4) + que se afirmo de cada una.

    Acepta URL cruda (la normaliza a referente_id, D-ver-1), referente_id directo,
    o content_hash (version exacta). Vista default = ultima version (D-ver-3); cada
    afirmacion conserva su pin a content_hash, nunca a la URL mutable.
    """
    data = aec_resolve(params.locator)
    if data is None:
        return json.dumps({"error": f"referente no encontrado: '{params.locator}'"},
                          ensure_ascii=False)
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


# ════════════════════════════════════════════════════════════════
# TOOL 4: aec_get_necesidad
# ════════════════════════════════════════════════════════════════

class GetNecesidadInput(BaseModel):
    """Parametros para la traza descendente de una necesidad."""
    nec_id: str = Field(..., description="id de la necesidad", min_length=1)


@mcp.tool(name="aec_get_necesidad", annotations=_ann("AEC Get Necesidad (descending trace)"))
def t_aec_get_necesidad(params: GetNecesidadInput) -> str:
    """Traza descendente: que trajo una indagacion y que sobrevivio.

    De una necesidad hacia abajo: consultas -> referencias(version) ->
    afirmaciones que sobrevivieron de cada referencia. La cara espejo de aec_get_via.
    """
    data = aec_get_necesidad(params.nec_id)
    if data is None:
        return json.dumps({"error": f"necesidad no encontrada: '{params.nec_id}'"},
                          ensure_ascii=False)
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


# ── App con health check + MCP ──
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


async def health(request):
    return JSONResponse({
        "status": "ok",
        "service": "ek_chuah_mcp",
        "version": "0.1.0",
    })


# ════════════════════════════════════════════════════════════════
# SUPERFICIE BFF (REST read-only) de granos AEC
# ════════════════════════════════════════════════════════════════
# HANDOFF CodeMCP->CodeAEC 2026-12-17 (patron "El Torno"), edicion 2026-12-18.
# Fachada fail-closed delante de la superficie aec_* para un consumidor externo
# no-confiable (un "Argos de granos", un Hub, un arnes como Duet) que deba LEER
# granos read-only SIN hablar MCP ni tocar la boveda (DB/credenciales).
#
# Leccion de la edicion 2026-12-18 del HANDOFF (superficie Argos ya desplegada):
# consumidor distinto -> superficie Y bearer APARTE, no se cuelga del gate de
# otro. Por eso /granos/v1/* con GRANOS_BEARER_TOKEN propio, aislado.
#
# Los 4 candados calcados (HANDOFF §2): (1) bearer fail-closed leido POR request;
# (2) solo-lectura por superficie -- reusa queries.aec_* (una sola fuente de
# logica), cero write path, y vive en el app Starlette EXTERIOR, fuera del
# host-guard MCP; (3) allowlist deny-by-default hardcodeada server-side,
# candidatos-antes-de-truncar; (4) default 503 sin config.
# Lo que granos ANADE (HANDOFF §3) NO se re-implementa aqui: I3 (cada hit con
# stub de via) e I4 (pin a content_hash) ya los garantiza aec_search; la membrana
# (sirve nivel 2+3, nunca nivel 1; nunca GET a la web) ya la garantiza queries.py.
# Esta fachada solo se ANTEPONE a la superficie aec_*; no la re-disena.

# Eje de la allowlist = afirmacion.tipo (decision CodeAEC, HANDOFF §4): graph_aec
# NO tiene columna project (todo es ek-chuah -> filtrar por proyecto seria no-op),
# asi que el eje categorico real es `tipo`. Hardcodeada deny-by-default: un tipo
# nuevo que aparezca en el grafo NO se sirve hasta anadirlo aqui con code review.
GRANOS_ALLOWED_TIPOS = frozenset({"claim", "decision", "descriptiva"})

# Pool de candidatos antes de filtrar por allowlist y truncar al limit del cliente
# (candidatos-antes-de-truncar, HANDOFF §2.3). 50 = techo de aec_search.
GRANOS_CANDIDATE_LIMIT = 50


def _granos_token_ok(auth_header: Optional[str], env_var: str = "GRANOS_BEARER_TOKEN"):
    """Bearer fail-closed, leido POR request (no al import). Tiempo constante.

    None  -> sin token configurado -> fail-closed (503)
    False -> token ausente o invalido (401)
    True  -> autorizado
    """
    expected = os.environ.get(env_var, "").strip()
    if not expected:
        return None
    if not auth_header or not auth_header.startswith("Bearer "):
        return False
    presented = auth_header[len("Bearer "):].strip()
    # compare_digest: comparacion en tiempo constante (anti timing attack).
    return hmac.compare_digest(presented, expected)


def _granos_tipo_permitido(tipo) -> bool:
    return tipo in GRANOS_ALLOWED_TIPOS


def _granos_filter_hits(hits: list, limit: int) -> list:
    """Deja solo hits cuyo `tipo` este en la allowlist; trunca a limit preservando
    el orden (los hits ya vienen rankeados). Deny-by-default: tipo desconocido cae."""
    out = []
    for h in hits:
        if _granos_tipo_permitido(h.get("tipo")):
            out.append(h)
            if len(out) >= limit:
                break
    return out


def _granos_search_payload(query: str, limit: int) -> dict:
    """aec_search (SOLO vigentes) + filtro allowlist por tipo. Preserva I3: cada
    hit conserva su stub de via. Nunca expone include_superadas al exterior."""
    res = aec_search(query, GRANOS_CANDIDATE_LIMIT, include_superadas=False)
    hits = _granos_filter_hits(res.get("hits", []), limit)
    payload = {
        "count": len(hits),
        "query": query,
        "mode": res.get("mode"),
        "cobertura_embedding": res.get("cobertura_embedding"),
        "hits": hits,
    }
    # vecinos_debiles: tambien filtrados por allowlist (no fugar un tipo prohibido
    # ni como vecino debil). Son ruido inspeccionable, no respuesta: no se truncan.
    vd = [h for h in res.get("vecinos_debiles", []) if _granos_tipo_permitido(h.get("tipo"))]
    if vd:
        payload["vecinos_debiles"] = vd
    return payload


async def _granos_guard(request, env_var: str = "GRANOS_BEARER_TOKEN",
                        service: str = "granos BFF"):
    """JSONResponse de rechazo, o None si autorizado. None=503, False=401.

    env_var/service dejan reusar el guard para una segunda superficie (otro
    consumidor -> otro bearer) sin duplicar el chequeo en tiempo constante.
    """
    auth = _granos_token_ok(request.headers.get("Authorization"), env_var)
    if auth is None:
        return JSONResponse(
            {"error": f"{service} no configurado en el servidor"}, status_code=503)
    if not auth:
        return JSONResponse({"error": "no autorizado"}, status_code=401)
    return None


async def granos_search(request):
    """POST /granos/v1/search -- indice anti-re-investigacion, fachada fail-closed.

    Body: {"query": str, "limit"?: 1-50}. Cada hit trae stub de via (I3). Solo
    afirmaciones vigentes y de tipo en la allowlist.
    """
    rejected = await _granos_guard(request)
    if rejected is not None:
        return rejected
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    query = (body.get("query") or "").strip() if isinstance(body, dict) else ""
    if not query:
        return JSONResponse({"error": "campo 'query' requerido"}, status_code=400)
    limit = body.get("limit", 10)
    if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= 50):
        return JSONResponse({"error": "campo 'limit' fuera de rango (1-50)"}, status_code=400)
    try:
        payload = _granos_search_payload(query, limit)
    except Exception:  # noqa: BLE001
        logger.exception("granos_search backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    return JSONResponse(payload)


async def granos_via(request):
    """POST /granos/v1/via -- via ascendente completa de una afirmacion (I3).

    Body: {"af_id": str}. Deny-by-default: resuelve SOLO afirmaciones vigentes
    (estatus='afirmado') y de tipo en la allowlist; cualquier otra -> 404, sin
    revelar si existe (la via no es puerta trasera a la allowlist ni al historial
    de reconsideracion, que es forensia interna).
    """
    rejected = await _granos_guard(request)
    if rejected is not None:
        return rejected
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    af_id = (body.get("af_id") or "").strip() if isinstance(body, dict) else ""
    if not af_id:
        return JSONResponse({"error": "campo 'af_id' requerido"}, status_code=400)
    try:
        data = aec_get_via(af_id)
    except Exception:  # noqa: BLE001
        logger.exception("granos_via backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    if data is None:
        return JSONResponse({"error": "afirmacion no encontrada"}, status_code=404)
    af = data.get("afirmacion") or {}
    if af.get("estatus") != "afirmado" or not _granos_tipo_permitido(af.get("tipo")):
        # fuera de la ventana del consumidor externo: indistinguible de no-encontrada
        return JSONResponse({"error": "afirmacion no encontrada"}, status_code=404)
    return JSONResponse(data)


mcp_http = mcp.http_app()

app = Starlette(
    routes=[
        Route("/health", health),
        Route("/granos/v1/search", granos_search, methods=["POST"]),
        Route("/granos/v1/via", granos_via, methods=["POST"]),
    ],
    lifespan=mcp_http.lifespan,
)
app.mount("/", mcp_http)

if __name__ == "__main__":
    import uvicorn
    print(f"Ek-Chuah MCP (MCP-AEC) -- on {MCP_HOST}:{MCP_PORT}")
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT)
