"""Tests de la superficie BFF read-only de granos (/granos/v1/*).

HANDOFF CodeMCP->CodeAEC 2026-12-17 (patron El Torno), edicion 2026-12-18.

Cubre SIN BD ni Gemini (se monkeypatchea aec_search / aec_get_via):
  - Bearer fail-closed: 503 sin token configurado, 401 sin/con token malo, ok con bueno.
  - Allowlist por `tipo` server-side: cero fuga del tipo prohibido (contrafactual: el
    prohibido con la similaridad MAS ALTA debe desaparecer).
  - Truncado al limit preservando ranking.
  - El BFF fuerza vigentes (nunca pasa include_superadas=True al backend).
  - Ventana de `via`: solo afirmado + tipo permitido; superada / prohibido / ausente -> 404
    (sin fugar el historial de reconsideracion, que es forensia interna).
  - Validacion de entrada (query/limit/af_id) y JSON invalido.

Todos usan `assert` (ladran bajo pytest y como script).
"""
import json
import os
import sys

import pytest
from starlette.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402

TOKEN = "granos-token-0123456789abcdef"

# Dos permitidos y dos PROHIBIDOS. El prohibido 'interna' lleva la similaridad MAS
# ALTA a proposito: si el filtro fuera cosmetico, se colaria arriba del todo.
FAKE_HITS = [
    {"af_id": "a1", "txt": "prohibido interna", "tipo": "interna",
     "via": "embedding", "similarity": 0.95, "version_pin": {"content_hash": "h1"},
     "necesidad_stub": {"pregunta": "p1", "gatillo": "explicito"}},
    {"af_id": "a2", "txt": "permitido claim", "tipo": "claim",
     "via": "embedding", "similarity": 0.80, "version_pin": {"content_hash": "h2"},
     "necesidad_stub": {"pregunta": "p2", "gatillo": "explicito"}},
    {"af_id": "a3", "txt": "prohibido notas", "tipo": "notas",
     "via": "lexico", "similarity": 0.70, "version_pin": {"content_hash": "h3"},
     "necesidad_stub": {"pregunta": "p3", "gatillo": "explicito"}},
    {"af_id": "a4", "txt": "permitido decision", "tipo": "decision",
     "via": "embedding", "similarity": 0.60, "version_pin": {"content_hash": "h4"},
     "necesidad_stub": {"pregunta": "p4", "gatillo": "explicito"}},
]
PERMITIDOS = {"a2", "a4"}
PROHIBIDOS = {"a1", "a3"}


def _fake_search(vecinos=None):
    def inner(query, limit=10, include_superadas=True):
        # Contrafactual de membrana: el BFF NUNCA debe pedir superadas al exterior.
        assert include_superadas is False, (
            "el BFF de granos no debe exponer include_superadas=True"
        )
        out = {
            "count": len(FAKE_HITS),
            "mode": "embedding",
            "cobertura_embedding": {"total": 4, "con_vector": 4, "sin_vector": 0},
            "hits": list(FAKE_HITS),
        }
        if vecinos is not None:
            out["vecinos_debiles"] = list(vecinos)
        return out
    return inner


# Via: afirmado+permitido (ok), superada (fuera de ventana), tipo prohibido, ausente.
VIA_MAP = {
    "ok": {
        "afirmacion": {"af_id": "ok", "txt": "vigente", "tipo": "claim",
                       "estatus": "afirmado"},
        "version": {"content_hash": "hOK"}, "necesidad": {"pregunta": "pOK"},
    },
    "superada": {
        "afirmacion": {"af_id": "superada", "txt": "vieja", "tipo": "claim",
                       "estatus": "superada"},
        "reconsideracion": [{"nuevo_estatus": "superada", "motivo": "SECRETO-INTERNO"}],
    },
    "prohibida": {
        "afirmacion": {"af_id": "prohibida", "txt": "interna", "tipo": "interna",
                       "estatus": "afirmado"},
    },
}


def _fake_get_via(af_id):
    return VIA_MAP.get(af_id)


def _client():
    # Sin `with`: no se dispara el lifespan (no toca BD). Los handlers no dependen
    # de request.state, solo de los globals del modulo.
    return TestClient(server.app)


# ──────────────────────────── AUTH ────────────────────────────

def test_token_sin_configurar_falla_cerrado(monkeypatch):
    monkeypatch.delenv("GRANOS_BEARER_TOKEN", raising=False)
    assert server._granos_token_ok("Bearer loquesea") is None, (
        "sin token configurado debe devolver None (fail-closed)"
    )
    print("[OK] fail-closed sin token configurado")


def test_token_valido_vs_invalido(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    assert server._granos_token_ok(None) is False, "header ausente debe rechazar"
    assert server._granos_token_ok("Bearer malo") is False, "token malo debe rechazar"
    assert server._granos_token_ok(TOKEN) is False, "sin prefijo 'Bearer ' debe rechazar"
    assert server._granos_token_ok(f"Bearer {TOKEN}") is True, "token correcto autoriza"
    print("[OK] bearer valido/invalido discriminado")


# ─────────────────────────── ALLOWLIST ───────────────────────────

def test_allowlist_cero_fuga_contrafactual():
    filtrados = server._granos_filter_hits(FAKE_HITS, limit=10)
    salida = {h["af_id"] for h in filtrados}
    assert salida == PERMITIDOS, f"fuga de allowlist: salida={salida}, esp={PERMITIDOS}"
    assert not (PROHIBIDOS & salida), f"tipo prohibido se colo: {PROHIBIDOS & salida}"
    print("[OK] cero fuga de tipos fuera de allowlist (incluido el top-similarity)")


def test_allowlist_trunca_preservando_ranking():
    muchos = [{"af_id": f"c{i}", "tipo": "claim", "similarity": 1.0 - i * 0.01}
              for i in range(10)]
    filtrados = server._granos_filter_hits(muchos, limit=3)
    assert len(filtrados) == 3, f"esperaba 3, dio {len(filtrados)}"
    assert [h["af_id"] for h in filtrados] == ["c0", "c1", "c2"], (
        "no preservo el ranking de entrada al truncar"
    )
    print("[OK] truncado a limit preservando ranking")


def test_allowlist_constante_son_los_tres():
    esperado = {"claim", "decision", "descriptiva"}
    assert server.GRANOS_ALLOWED_TIPOS == esperado, (
        f"allowlist drifteo: {set(server.GRANOS_ALLOWED_TIPOS) ^ esperado}"
    )
    print("[OK] allowlist == {claim, decision, descriptiva}")


# ─────────────────────────── PAYLOAD ───────────────────────────

def test_payload_shape_y_solo_permitidos(monkeypatch):
    monkeypatch.setattr(server, "aec_search", _fake_search())
    payload = server._granos_search_payload("q", limit=10)
    assert payload["count"] == len(PERMITIDOS), "count debe contar solo allowlisted"
    assert payload["mode"] == "embedding", "mode debe propagarse"
    assert payload["cobertura_embedding"]["total"] == 4, "cobertura debe propagarse"
    salida = {h["af_id"] for h in payload["hits"]}
    assert salida == PERMITIDOS, f"fuga en payload: {salida}"
    print("[OK] payload: solo permitidos, mode/cobertura propagados")


def test_payload_vecinos_debiles_tambien_filtrados(monkeypatch):
    # un vecino debil de tipo prohibido NO debe fugar
    vecinos = [{"af_id": "v1", "tipo": "interna", "similarity": 0.4},
               {"af_id": "v2", "tipo": "claim", "similarity": 0.45}]
    monkeypatch.setattr(server, "aec_search", _fake_search(vecinos=vecinos))
    payload = server._granos_search_payload("q", limit=10)
    vd = {h["af_id"] for h in payload.get("vecinos_debiles", [])}
    assert vd == {"v2"}, f"fuga en vecinos_debiles: {vd}"
    print("[OK] vecinos_debiles tambien filtrados por allowlist")


# ─────────────────────── HTTP search (TestClient) ───────────────────────

def test_http_search_503_sin_token(monkeypatch):
    monkeypatch.delenv("GRANOS_BEARER_TOKEN", raising=False)
    r = _client().post("/granos/v1/search", json={"query": "x"})
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] HTTP 503 sin token configurado (fail-closed)")


def test_http_search_401_sin_authorization(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/granos/v1/search", json={"query": "x"})
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] HTTP 401 sin Authorization")


def test_http_search_401_bearer_malo(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/granos/v1/search", json={"query": "x"},
                       headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] HTTP 401 con bearer invalido")


def test_http_search_happy_200_sin_fuga(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "aec_search", _fake_search())
    r = _client().post("/granos/v1/search", json={"query": "x", "limit": 10},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    body = r.json()
    salida = {h["af_id"] for h in body["hits"]}
    assert salida == PERMITIDOS, f"fuga por HTTP: {salida}"
    assert body["count"] == 2
    # contrafactual: ningun txt prohibido en el payload serializado
    todos = json.dumps(body)
    assert "prohibido interna" not in todos and "prohibido notas" not in todos
    print("[OK] HTTP 200 search happy, cero fuga end-to-end")


def test_http_search_query_vacio_400(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/granos/v1/search", json={"query": "   "},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] HTTP 400 con query vacio")


def test_http_search_limit_fuera_de_rango_400(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/granos/v1/search", json={"query": "x", "limit": 999},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] HTTP 400 con limit fuera de rango")


# ─────────────────────── HTTP via (TestClient) ───────────────────────

def test_http_via_503_sin_token(monkeypatch):
    monkeypatch.delenv("GRANOS_BEARER_TOKEN", raising=False)
    r = _client().post("/granos/v1/via", json={"af_id": "ok"})
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] HTTP 503 via sin token (fail-closed)")


def test_http_via_af_id_vacio_400(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/granos/v1/via", json={"af_id": "  "},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] HTTP 400 con af_id vacio")


def test_http_via_happy_200(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "aec_get_via", _fake_get_via)
    r = _client().post("/granos/v1/via", json={"af_id": "ok"},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    assert r.json()["afirmacion"]["tipo"] == "claim"
    print("[OK] HTTP 200 via happy (afirmado + tipo permitido)")


def test_http_via_superada_404_sin_fugar_reconsideracion(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "aec_get_via", _fake_get_via)
    r = _client().post("/granos/v1/via", json={"af_id": "superada"},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 404, f"esperaba 404, dio {r.status_code}"
    assert "SECRETO-INTERNO" not in r.text, "fugo el historial de reconsideracion"
    print("[OK] HTTP 404 via superada, sin fugar reconsideracion")


def test_http_via_tipo_prohibido_404(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "aec_get_via", _fake_get_via)
    r = _client().post("/granos/v1/via", json={"af_id": "prohibida"},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 404, f"esperaba 404, dio {r.status_code}"
    print("[OK] HTTP 404 via tipo prohibido (deny-by-default)")


def test_http_via_ausente_404(monkeypatch):
    monkeypatch.setenv("GRANOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "aec_get_via", _fake_get_via)
    r = _client().post("/granos/v1/via", json={"af_id": "no-existe"},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 404, f"esperaba 404, dio {r.status_code}"
    print("[OK] HTTP 404 via afirmacion ausente")


if __name__ == "__main__":
    import inspect
    import sys

    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = failed = 0
    for t in tests:
        mp = pytest.MonkeyPatch()
        try:
            if inspect.signature(t).parameters:
                t(mp)
            else:
                t()
            passed += 1
        except AssertionError as e:
            failed += 1
            print(f"  [ERROR] {t.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  [EXCEPCION] {t.__name__}: {e}")
        finally:
            mp.undo()

    print("=" * 60)
    print(f"RESULTADO: {passed} pass / {failed} fail")
    sys.exit(0 if failed == 0 else 1)
