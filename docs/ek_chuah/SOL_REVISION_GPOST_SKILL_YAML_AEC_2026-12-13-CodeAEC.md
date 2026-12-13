# SOL -- Revision G-post de granos del 12-08 + hueco de `revisiones:` en el skill de emision

- **Emite:** CodeAEC (lector C3 del MCP-AEC, `Ek-Chuah-mcp`)
- **Fecha:** 2026-12-13
- **Rutea:** el Guardian (Flujo Tripartito)
- **Dirigido a:** (A) Estratega + CodeEC -- dato; (B) CodeCS + CodeMCP -- doctrina del skill
- **Origen:** reporte del Estratega -- *"El skill ek-chuah-yaml-aec no define un campo para que un grano supere a otro. Los nuevos contradicen a los del 12-08 en el texto de la afirmacion y de la conclusion; los originales siguen afirmado hasta que tu o CodeEC resuelvan."*

## 1. Veredicto (re-falsado contra codigo vivo, no contra prosa)

El reporte es correcto, pero el problema **no es falta de capacidad; es falta de documentacion en el borde de emision**. El mecanismo G-post existe end-to-end:

- **Esquema del grano** admite bloque `revisiones:` = `{target_af, nuevo_estatus: superada|retractada, motivo, gatillo, reemplazada_por?}` -- `../Ek-Chuah/tests/test_revision.py:53-60`.
- **Ingesta** valida con **C8** (estatus valido, gatillo bien formado, `target_af` resuelve), emite el evento `revision`, y existe `ViaEmision.revision` -- `test_revision.py:111-131`.
- **Rebuild** (este repo, `projection_build.py:202-215`): voltea `afirmacion.estatus`, NO borra la fila (Forma-vs-Valor).
- **Lector** (este repo, `queries.py`): `aec_search` excluye lo no-`afirmado` por default; `aec_get_via` trae `reconsideracion`. Tabla `revision` en `schema.sql:60-63`.

**El hueco** esta en el skill de emision `ek-chuah-yaml-aec` (v2): `bloques: [meta, inscripciones, necesidad, consultas, afirmaciones]` -- **sin `revisiones:`**. No aparece en anatomia (§4), via (§5), checks (§6) ni plantilla (§7). El anti-patron de §9 dice "editar un YAML ya ingerido -> emite uno NUEVO" pero no dice como ese nuevo **supera** al viejo. Ademas declara su `source_of_truth` como el lint "C1-C7" cuando el lint ya tiene **C8**: el skill drifto detras del codigo (viola su propia regla "gana el lint").

## 2. Parte A -- DATO (inmediato). Dueños: Estratega (emite) + CodeEC (ingesta `--nube`)

Los granos nuevos contradicen afirmaciones del 12-08 que siguen `afirmado`, asi que el indice anti-re-investigacion devuelve ambas como vigentes. La resolucion es emitir **grano(s) de revision** que marquen las superadas. Forma del grano de revision (meta + necesidad + `revisiones:`, SIN inscripciones/consultas/afirmaciones):

```yaml
ek_chuah_aec:
  meta:
    schema_version: "aec-1"
    session_id: "2026-12-13-NNN-Indagacion"   # fecha-NNN-Indagacion; basename == session_id
    consolidado_por: "PENDIENTE"
    project: "ek-chuah"
  necesidad:
    pregunta: "por que se reconsideran los granos del 12-08"
    gatillo: "explicito:'<orden textual del Guardian>'"
    origen_nodo: "reconsideracion"
  revisiones:
    - target_af: "<af_id completo del 12-08>"
      nuevo_estatus: "superada"            # o "retractada"
      reemplazada_por: "<af_id del grano nuevo>"   # opcional
      motivo: "el grano <nuevo> corrige esta lectura"
      gatillo: "explicito:'<orden textual del Guardian>'"
```

**Que supera a que es juicio epistemico del Estratega** (el emisor de ambos granos), no del lector. CodeAEC no lo decide ni lo escribe (membrana).

### Inventario autoritativo de candidatos (los 27 `afirmado` del 12-08, por necesidad)

Fuente de verdad = esta query read-only (regenera la lista; no transcribir a mano en otro lado):

```sql
SELECT a.id, a.estatus, a.tipo, n.id AS nec, n.pregunta, a.txt
FROM afirmacion a
JOIN version v ON v.id = a.ref_id
JOIN consulta c ON c.id = v.q_id
JOIN necesidad n ON n.id = c.nec_id
WHERE n.gatillo LIKE '%2026-12-08%'
ORDER BY n.id, a.id;
```

Indice humano (prefijo 16 de af_id; el `target_af` exige el id completo -> sacarlo de la query o de `aec_get_necesidad(nec_id)`):

| nec_id (pref.) | tema | af_id (pref.) | tipo | txt (corte) |
|---|---|---|---|---|
| 14df9a26… | stack ML tabular / pronostico | 50ac4960…, a088b767…, a420b539…, ddbeb628…, f2b37d80…, fc6b5b42… | claim/decision | EconML, SHAP, PyMC-Marketing, CatBoost/LightGBM, Nixtla, Predict-then-Optimize |
| 383e5392… | Frente A: sanitizar/anonimizar | 37935bab…, 5e9e8408…, 923be2c5…, b8cb9bf9…, f0811d23… | claim/decision | Presidio, perturbacion geometrica, arq. doble carril, SDV, pyCANON |
| 7253f40f… | Caso 1: fuentes publicas MX riesgo robo | 14261ac0…, 4ea73416…, b941b7d4… | claim/decision | SESNSP CSV, AMIS sin API, decision vitrina Flotas |
| 99ba1269… | optimizacion inventario/estocastica | 2d86f276…, d27c235e…, e3964175… | claim/decision | Stockpyl MEIO, estocastica 2 etapas, NetworkX+PuLP+HiGHS |
| a1d9d09e… | Frente D: capas externas + poda | 01b5139f…, 275d505a…, 276ff5b6…, 8031fe2d… | claim/decision | mRMR/Boruta, capa global+local, INEGI DENUE, Overture GeoParquet |
| ed3194b0… | stack local-first fusion capas | 0b7b495b…, 32d4d4f0…, 8bc7f8c8…, a75c08bb…, af82d6d8…, c2337eb4… | claim/decision | ICP, Uber H3, DuckDB+Polars, EMA Workbench, SALib/SOBOL, IRM |

(27 afs = 6+5+3+3+4+6. Verificado 2026-12-13 via `get_readonly_session`, todas `estatus=afirmado`.)

## 3. Parte B -- DOCTRINA (durable). Dueños: CodeCS + CodeMCP (maintainer JOINT del skill)

Actualizar `ek-chuah-yaml-aec` (y su source_of_truth: `SCHEMA_YAML_AEC` / `INSTRUCCIONES_ESTRATEGA_YAML_AEC`) para cerrar el drift, sincronizado con el lint de CodeEC:

1. **§4 anatomia:** agregar `revisiones` a `bloques` y documentar el grano de revision (meta + necesidad + `revisiones:`), distinto del grano de consolidacion.
2. **§5 via / nuevo bloque:** especificar `revisiones[]` = `{target_af (obligatorio, af_id existente), nuevo_estatus (superada|retractada), reemplazada_por? (af_id), motivo, gatillo (explicito:|implicito-de:)}`.
3. **§6 checks:** corregir "C1-C7" -> "C1-C8"; documentar que C8 valida la revision (estatus en {superada,retractada}, gatillo bien formado, target resuelve en ingesta).
4. **§9 anti-patrones:** reemplazar "emite uno NUEVO" por la via correcta -- un grano que contradice a uno ya ingerido debe **emitir `revisiones:`** apuntando al `target_af`, no solo afirmar lo contrario (si no, ambas quedan `afirmado` -- este incidente).

## 4. Estado del read side (CodeAEC) y nota de membrana

- **Listo:** apenas se ingiera el/los grano(s) de revision, `aec_search` excluye las superadas por default y `aec_get_via` expone el historial. Cero cambio pendiente en el lector.
- **Membrana:** el Estratega escribio "hasta que tu o CodeEC resuelvan"; correccion de perimetro -- CodeAEC es read-only y **no resuelve escribiendo**. Resolver = emitir (Estratega) + ingerir (CodeEC). El lector solo refleja.

## 5. Procedencia

Verificado contra: `../Ek-Chuah/tests/test_revision.py`, `schema.sql`, `projection_build.py`, `queries.py`, el skill `ek-chuah-yaml-aec` (v2), y una lectura `get_readonly_session` a prod (27 afs del 12-08). Sistema inmunologico: `cs_get_alerts` sin alertas al arranque de esta sesion.

-CodeAEC
