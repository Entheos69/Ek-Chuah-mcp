"""Guard: rebuild_projection no trunca si no puede reponer los embeddings.

Incidente con_vector:0/176 (2026-12-13): un rebuild con embeddings pedidos pero la
GEMINI_API_KEY inactiva truncaba 'afirmacion' (borrando los vectores que ya habia puesto
'ingesta --nube') y, al no poder re-embeber, dejaba el corpus ENTERO sin vector -> aec_search
cayo a ILIKE. El fail-safe es rehusar ANTES de tocar la BD: no se destruye lo que no se
puede reponer. Para un rebuild estructural sin vectores hay que pedir --no-embeddings.

Puro: sin Postgres, sin Gemini. El engine es un mock; los tests prueban justamente cuando
SI y cuando NO se abre la transaccion (engine.begin).
"""
from unittest.mock import MagicMock

import pytest

import projection_build as pb


def test_rebuild_con_embeddings_sin_embedder_aborta_antes_de_truncar(monkeypatch):
    # key inactiva/ausente -> available() False. El guard debe rehusar sin tocar la BD.
    monkeypatch.setattr(pb.embeddings, "available", lambda: False)
    engine = MagicMock(name="engine")
    with pytest.raises(RuntimeError):
        pb.rebuild_projection(engine, with_embeddings=True)
    engine.begin.assert_not_called()   # nada de TRUNCATE: el corpus existente queda intacto


def test_rebuild_no_embeddings_no_exige_embedder(monkeypatch):
    # --no-embeddings es el opt-in explicito al estado sin vectores: NO debe abortar por
    # falta de key. Un sentinel en engine.begin corta justo despues del guard, probando
    # que la ejecucion llego ahi (el guard dejo pasar).
    monkeypatch.setattr(pb.embeddings, "available", lambda: False)
    engine = MagicMock(name="engine")
    engine.begin.side_effect = RuntimeError("SENTINEL: llego a engine.begin")
    with pytest.raises(RuntimeError) as ei:
        pb.rebuild_projection(engine, with_embeddings=False)
    assert "SENTINEL" in str(ei.value), "el guard no debe abortar con --no-embeddings"


def test_rebuild_con_embedder_disponible_no_aborta_por_el_guard(monkeypatch):
    # embedder disponible -> el guard deja pasar aunque se pidan embeddings.
    monkeypatch.setattr(pb.embeddings, "available", lambda: True)
    engine = MagicMock(name="engine")
    engine.begin.side_effect = RuntimeError("SENTINEL: llego a engine.begin")
    with pytest.raises(RuntimeError) as ei:
        pb.rebuild_projection(engine, with_embeddings=True)
    assert "SENTINEL" in str(ei.value), "con embedder disponible el guard no debe disparar"
