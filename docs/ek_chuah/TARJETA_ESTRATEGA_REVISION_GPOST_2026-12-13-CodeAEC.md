# Tarjeta Estratega -- Como un grano SUPERA a otro (revision G-post)

> Para el Estratega(t+1), que no recuerda esta conversacion. Autocontenida.

## El problema (en una linea)
Emitiste granos nuevos que **contradicen** afirmaciones del 12-08, pero contradecir
**no** supera: las viejas siguen `afirmado` y el lector devuelve ambas. El indice
anti-re-investigacion queda con dos lecturas opuestas vivas.

## La regla que faltaba en tu skill
**Contradecir != superar.** Para que un grano nuevo retire a uno ya ingerido, el grano
lleva un bloque **`revisiones:`** (hoy no esta en el skill `ek-chuah-yaml-aec`; si esta
en el lint `ingesta.py` como check **C8** y en el rebuild). Un grano de revision es de
forma distinta: solo **meta + necesidad + revisiones** (sin inscripciones/consultas/
afirmaciones).

## Plantilla (copia y rellena)
```yaml
ek_chuah_aec:
  meta:
    schema_version: "aec-1"
    session_id: "2026-12-13-NNN-Indagacion"   # basename del archivo == session_id
    consolidado_por: "PENDIENTE"               # lo pone el actor local
    project: "ek-chuah"
  necesidad:
    pregunta: "por que se reconsideran los granos del 12-08"
    gatillo: "explicito:'<orden textual del Guardian>'"
    origen_nodo: "reconsideracion"
  revisiones:
    - target_af: "<af_id COMPLETO del 12-08 que queda superado>"
      nuevo_estatus: "superada"              # superada (hay reemplazo) | retractada (se cae sin reemplazo)
      reemplazada_por: "<af_id del grano nuevo>"   # opcional; omite si no hay reemplazo directo
      motivo: "<por que: que corrige el grano nuevo>"
      gatillo: "explicito:'<orden textual del Guardian>'"
    # repite un item por cada afirmacion del 12-08 a retirar
```

## Reglas C8 (te las valida el lint; cumplelas de una)
- `nuevo_estatus` solo `superada` o `retractada`. Nada mas (ej. "borrada" rebota C8).
- `gatillo` matchea `^(explicito:|implicito-de:)`. "hazlo" solo rebota.
- `target_af` debe **existir** en el grafo (se resuelve en ingesta). No inventes ids.
- Un YAML = una necesidad. Si revisas por varios motivos distintos, separa en granos.

## Los candidatos del 12-08 (27 afirmaciones, todas `afirmado`)
**Tu decides cual supera cual** -- tu emitiste ambos granos; es juicio epistemico tuyo,
no del lector. Por necesidad (tema):

1. stack ML tabular / pronostico (6): EconML, SHAP, PyMC-Marketing, CatBoost/LightGBM, Nixtla, Predict-then-Optimize
2. **Frente A -- anonimizar/sanitizar (5):** Presidio, perturbacion geometrica, arq. doble carril, SDV, pyCANON
3. **Caso 1 -- fuentes publicas MX riesgo robo (3):** SESNSP CSV, AMIS sin API, decision vitrina Flotas
4. optimizacion inventario/estocastica (3): Stockpyl MEIO, estocastica 2 etapas, NetworkX+PuLP+HiGHS
5. **Frente D -- capas externas + poda (4):** mRMR/Boruta, capa global+local, INEGI DENUE, Overture GeoParquet
6. stack local-first fusion (6): ICP, Uber H3, DuckDB+Polars, EMA Workbench, SALib/SOBOL, IRM

Los `af_id` completos los tiene el actor local (CodeEC/Guardian) con esta query o con
`aec_get_necesidad(nec_id)`:
```sql
SELECT a.id, n.pregunta, a.txt FROM afirmacion a
JOIN version v ON v.id=a.ref_id JOIN consulta c ON c.id=v.q_id JOIN necesidad n ON n.id=c.nec_id
WHERE n.gatillo LIKE '%2026-12-08%' ORDER BY n.id, a.id;
```
Tambien puedes verificar por el lector: `aec_search("<tema>")` -> cada hit trae su `af_id`.

## Handoff (quien hace que)
1. **TU (Estratega):** emites el/los grano(s) de revision. `content_hash`/`capture_ts` no aplican aqui (no hay roca nueva). Entregas al Guardian.
2. **CodeEC:** `ingesta --nube` -> lint C8 -> voltea el estatus de cada `target_af` (no borra; Forma-vs-Valor).
3. **Lector (CodeAEC):** automatico -- `aec_search` deja de devolver las superadas; `aec_get_via` conserva el historial.

## Verificacion (cierra tu, Estratega)
Tras la ingesta: `aec_search("<tema reconsiderado>")` ya no devuelve la vieja como hit
vigente; `aec_get_via(<af_id viejo>)` muestra `reconsideracion` con tu motivo.

-- Preparada por CodeAEC (lector C3) el 2026-12-13. Detalle completo: SOL_REVISION_GPOST_SKILL_YAML_AEC_2026-12-13-CodeAEC.md
