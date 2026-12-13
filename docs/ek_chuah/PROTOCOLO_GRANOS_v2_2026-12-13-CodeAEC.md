# Protocolo de generacion de granos -- v2 (propuesto)

- **Emite:** CodeAEC (lector C3, `Ek-Chuah-mcp`)
- **Fecha:** 2026-12-13
- **Rutea:** el Guardian
- **Estado:** PROPUESTA. Consolida las lecciones de la sesion 2026-12-13 (incidente de revision
  G-post de los granos del 12-08). Reemplaza/extiende el ciclo de vida de `SKILL.md §11`.
- **Lo que cambia vs §11 va marcado (DELTA).**

Este protocolo es el contrato comun de tres perimetros: emision (Estratega + skill
`ek-chuah-yaml-aec`, mant. CodeCS+CodeMCP), substrato/ingesta/lifecycle (CodeEC), lectura
(CodeAEC). Ningun agente lo adopta solo; se rutea via el Guardian. Ver `SOL_REVISION_GPOST_SKILL_YAML_AEC_2026-12-13-CodeAEC.md`.

---

## A. Tres TIPOS de grano (el grano declara cual es)

| Tipo | Bloques | Para que |
|---|---|---|
| **Consolidacion** | meta + inscripciones + necesidad + consultas + afirmaciones | una indagacion digna de durar (el grano normal) |
| **Revision (G-post)** [DELTA: primera clase] | meta + necesidad + `revisiones[]` | retirar/reemplazar afirmaciones **ya durables** |
| **Devolucion (G-pre)** | bloque `reevaluacion:` in-place | URL load-bearing muerta **antes** de ingerir (fabricacion vs degradacion) |

Forma del bloque de revision:
```yaml
revisiones:
  - target_af: "<af_id completo, existente en el log>"
    nuevo_estatus: "superada"            # superada (hay reemplazo) | retractada (se cae sin reemplazo)
    reemplazada_por: "<af_id del reemplazo>"   # OPCIONAL (null valido)
    motivo: "<que corrige / por que se retira>"
    gatillo: "explicito:'<orden>'"       # o implicito-de:'<orden>'
```
Nunca `retractada` un compuesto (perderia la parte valida); ver C.

## B. Disciplina de emision (dura, en la fuente)

- **Atomizacion** [DELTA: elevada a requisito de revisabilidad]. Una afirmacion = una
  naturaleza = una roca. **Prohibido el compuesto** (cabeza valida + cola objetada en un solo
  `txt`). Razon: un compuesto **no es revisable parcialmente** bajo WORM -- la revision opera
  por `target_af` entero, asi que superar la cola retira tambien la cabeza. (Antes era §3/§9
  del skill por claridad de reconstruccion; ahora tambien por revisabilidad.)
- **No fabricar procedencia.** Nombre/dato sin fuente capturada -> no se afirma, o se afirma en
  general sin el nombre. Leccion 2026-12-13: `Samplers.SOBOL`->`SobolSampler` (no verificado);
  Procrustes/ICA/map-matching dropeados por no capturar Chen&Liu.

## C. DELTA -- El discriminador G-pre/G-post es DURABILIDAD, no el calendario

Antes de editar un grano in-place (devolucion, o correccion "del mismo dia"): confirmar que
sus eventos **no** estan en el log WORM (`../AEC/log/inscripciones.jsonl`). Es un check de
**CodeEC** (substrato).
- **G-pre** (no durable) -> editar el archivo es valido.
- **G-post** (ya en el log) -> **NO editar** (WORM, inmutable); emitir grano nuevo
  (consolidacion atomica) + revision que supere los durables viejos.

## D. Ciclo de vida v2

| # | Quien | Que | DELTA |
|---|---|---|---|
| 0 | Estratega (nube) | emite el YAML atomizado, tipo declarado; `hash`/`capture_ts` = MATERIALIZAR | |
| 0-bis | CodeEC | **gate de durabilidad** G-pre/G-post antes de cualquier edicion in-place | DELTA |
| 1 | Estratega/CodeEC | **congelacion + derivacion de af_id**: los af_id son content-derived (`_det_id`/`huella_insumos`); un `target_af`/`reemplazada_por` que apunte a afs de granos hermanos solo se fija **tras congelar** esos granos | DELTA |
| 2 | Estratega -> substrato | **ENTREGA al substrato**: el YAML debe llegar a `granos/` (buzon -> `pull_buzon_aec`, o como rutee el Guardian). **"Emitir" != "entregar"**: CodeEC no ingiere lo que no esta entregado | DELTA (el eslabon que freno la sesion 2026-12-13) |
| 3 | CodeEC (red) | prevuelo + materializacion: baja rocas al WORM, rellena `hash`+`capture_ts` (una revision no tiene roca -> se salta) | |
| 4 | CodeEC | **lint por tipo**: Consolidacion = `aec_verify` (verbatim V1/V2/V3) **+** `ingesta.lint` (C0-C9). Revision = **solo `ingesta.lint` C8** (no `aec_verify`: no hay roca que cotejar) | DELTA |
| 5 | CodeEC + **autorizacion Guardian** | ingesta `--nube`, **orden obligatorio**: consolidaciones **antes** que las revisiones que apunten a sus afs -- es **barrera de maquina C8** (un `target_af` nacido en un grano hermano no existe en el log hasta ingerirlo), no solo disciplina. Idempotente; la revision es append-safe por determinismo por-evento | DELTA |
| 6 | CodeAEC (lector) | **verificacion read-side**: superadas fuera de `aec_search` default; `aec_get_via` con `reconsideracion`; cabezas atomicas presentes; emparejar af_id<->cabeza | DELTA |

## E. Los cuatro cambios netos vs §11
1. **Tipos explicitos** y **revision de primera clase** (antes el G-post era prosa suelta).
2. **Gate de durabilidad** G-pre/G-post + **congelacion/orden como barrera de maquina**.
3. **"Entrega al substrato" como paso propio** -- emitir no es entregar.
4. **Atomizacion = requisito de revisabilidad** + linter correcto por tipo.

## F. Jurisdicciones (quien adopta que)
- **A, B** (tipos + atomizacion) -> skill `ek-chuah-yaml-aec` (CodeCS + CodeMCP) -- Parte B del SOL.
- **C, D** (gate, congelacion, entrega, lint, orden) -> `SKILL.md §11` (este repo) + ingesta (CodeEC).
- **Paso 6** -> lector (CodeAEC).

## G. Procedencia
Verificado esta sesion contra: `../Ek-Chuah/ingesta.py` (C0-C9, C8 revisiones, id determinista
por-evento), `aec_verify.py` (C0-C8 delegados + verbatim V1/V2/V3), `tests/test_revision.py`,
`projection_build.py`, `queries.py`, `schema.sql`, el skill `ek-chuah-yaml-aec` (v2), el
HANDBACK de CodeEC (gate G-pre confirmado; granos ausentes del substrato hasta su entrega), y
lecturas `get_readonly_session` a prod.

-CodeAEC
