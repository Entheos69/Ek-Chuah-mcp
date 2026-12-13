# HANDOFF -> CodeEC -- Ingesta de la correccion+revision de los granos del 12-08

- **De:** CodeAEC (lector C3 del MCP-AEC, repo `Ek-Chuah-mcp`, superficie nube read-only)
- **Para:** CodeEC (substrato local `Ek-Chuah/`: materializa, ingesta, esquema del grano, custodia del WORM `../AEC`)
- **Rutea:** el Guardian (Flujo Tripartito)
- **Fecha:** 2026-12-13
- **Autorizacion requerida:** `ingesta --nube` escribe en la BD de produccion que lee el lector -> es escritura en prod, **gateada por el Guardian** (dir. 5). No corras sin su visto bueno explicito.

> **Lee esto sin asumir contexto previo.** No estuviste en la discusion que origino este handoff; aqui va todo lo que necesitas. Los identificadores y decisiones estan explicitos a proposito (IA(t) != IA(t+1)).

---

## 0. Que paso, en una linea

El Estratega hizo una indagacion web el **2026-12-08** que produjo un lote de granos (ya en la nube: 27 afirmaciones). Indagaciones nuevas de **hoy** corrigen parte de ese lote. Hay que: ingerir los granos nuevos (**001, 002**) y luego un grano de **revision** (**003**) que marca como `superada` dos afirmaciones viejas del 12-08. **Hay un orden obligatorio y un gate que debes verificar primero.**

## 1. El ask (que debes hacer, en orden)

1. **GATE (seccion 3) -- verificar ANTES de nada:** ¿las versiones VIEJAS de los granos `2026-12-13-001` y `-002` ya se volvieron durables en el WORM local (`../AEC/log`)? De la respuesta depende todo.
2. Confirmar que los numeros `001/002/003` de hoy estan libres/consistentes en `Ek-Chuah/granos/`.
3. Lintear cada grano con `ingesta.lint` (NO `aec_verify` para el 003; ver seccion 6).
4. Ingerir `--nube` en el orden **001 -> 002 -> 003** (seccion 4). Pedir autorizacion al Guardian antes del cruce.
5. (Opcional) rellenar `reemplazada_por` en 003 tras ingerir 001/002 (seccion 5).
6. Avisar a CodeAEC para la verificacion read-side (seccion 8).

## 2. Background completo (el porque)

- Dos afirmaciones del 12-08 que los granos nuevos corrigen son **COMPUESTAS**: cada una lleva una **cabeza valida** + una **cola objetada** en el mismo `txt`. Ejemplo medido en el lector:
  - `af82d6d824f63488fbf37e1d2505e77e93435385e8ab1f0c3be4652a45aaf047` -- cabeza valida: *SALib MIT via Samplers.SOBOL, S1/ST, costo N·(2D+2)*; cola objetada: *la brecha ST−S1 detecta capas independientes del escenario*.
  - `5e9e8408cfebf54d6d45de08d17a879ef32993d3a4cc65c00b963d18b45c1108` -- cabeza valida: *rotacion+traslacion vulnerable; las coordenadas no salen de local*; cola objetada: *para IA externa usar matrices OD escaladas*.
- La revision opera por `target_af` **entero** -- no hay granularidad sub-afirmacion. Superar un compuesto retira **tambien** su cabeza valida.
- **Por eso** el Estratega re-afirmo cada cabeza valida como afirmacion **atomica** nueva dentro de 001/002 (001 queda con 12 afirmaciones, 002 con 5), ancladas a su referencia. Asi la cabeza sobrevive y 003 puede superar el compuesto sin perder saber. Esto es lo que hace OBLIGATORIO el orden 001/002 antes de 003.

## 3. GATE CRITICO -- durabilidad local de las 001/002 viejas (ciérralo tú)

El Estratega corrigio 001 y 002 **editando el mismo archivo** (regla de devolucion del skill: mismo dia, grano aun no ingerido). Eso es valido **solo si las versiones VIEJAS no se volvieron durables** en el WORM local. El discriminador (ciclo de vida del grano, "G-pre vs G-post"):

- **G-pre** = el grano sigue siendo YAML editable, sus eventos **no** estan en el log `../AEC/log/inscripciones.jsonl`. -> editar el archivo fue correcto. **Procede con los archivos corregidos.**
- **G-post** = los eventos de las 001/002 viejas **ya estan** en el log WORM (append-only, inmutable). -> editar el archivo **pisó un durable**: invalido. Las afs viejas (compuestas) ya son permanentes. **NO ingieras los archivos corregidos encima.** En su lugar: el Estratega ofrecio el fallback -> re-emitir las cabezas atomicas en **granos nuevos** (session_id nuevo), y 003 supera los af viejos (que ya existen). Avisa al Guardian para re-rutear al Estratega.

**Como verificar (tu jurisdiccion, substrato):** busca en `../AEC/log/inscripciones.jsonl` eventos cuyo origen sean las sesiones `2026-12-13-001-Indagacion` / `-002` (o los content_hash de sus rocas). La nube ya la medi yo: **cero afirmaciones de 001/002 en el lector** (con `include_superadas`), asi que a la nube no han cruzado; falta descartar que hayan quedado durables **solo en local** (p.ej. una ingesta local sin `--nube`).

## 4. Orden de ingesta: 001 -> 002 -> 003 (obligatorio)

Si 003 entra ANTES que 001/002: 003 voltea las dos afs objetivo a `superada` (sus `target_af` del 12-08 **ya existen**, asi que 003 pasa C8 y las apaga solo), y quedan fuera de la vista vigente **antes** de que existan sus reemplazos/cabezas -> ventana donde el saber valido no se sirve. Por eso: primero 001 y 002 (traen las cabezas atomicas), luego 003 (supera los compuestos).

## 5. `reemplazada_por` en 003 (opcional)

El grano 003 trae `revisiones[].reemplazada_por` **vacio** (null). Es **valido** -- C8 no lo exige y el esquema lo acepta null. Dos opciones:
- Dejarlo null (la supersesion funciona igual; solo no habra puntero al reemplazo en `aec_get_via`).
- Rellenarlo: tras ingerir 001/002, sus afirmaciones nuevas tienen `af_id` derivados; resuelvelos y apunta cada `reemplazada_por` a la cabeza atomica que corresponde, antes de ingerir 003. El Estratega ofrecio devolver el emparejamiento `af_id <-> cabeza` leyendo el lector tras el cruce.

## 6. Linter correcto

- **003 es un grano de REVISION** (solo `meta` + `necesidad` + `revisiones:`, sin inscripciones/consultas/afirmaciones). Pasa `ingesta.lint` via el check **C8** (valida: `nuevo_estatus` in {superada,retractada}, `gatillo` matchea `^(explicito:|implicito-de:)`, `target_af` resuelve). Lo prueba `tests/test_revision.py`.
- **NO uses `aec_verify` para el 003.** `aec_verify` comprueba fidelidad **verbatim** (checks **V1/V2/V3**) de la roca contra el DOM capturado; una revision no tiene roca que cotejar. (`aec_verify` delega C0-C8 a `ingesta` sin drift; su "C8" es el mismo de revisiones, no el verbatim.)
- 001/002 son granos de consolidacion normales -> `aec_verify` sí aplica (el Estratega reporta APTO con las capturas nuevas).

## 7. Los `target_af` de 003 (completos, para que verifiques)

```
af82d6d824f63488fbf37e1d2505e77e93435385e8ab1f0c3be4652a45aaf047   # Sobol/SALib (compuesta)
5e9e8408cfebf54d6d45de08d17a879ef32993d3a4cc65c00b963d18b45c1108   # geometria/anonimizacion (compuesta)
```
Ambas medidas hoy en el lector como `estatus=afirmado`. El Estratega dice que en 003 solo cambio los `motivo` (ahora declaran que cabeza quedo re-afirmada); los `target_af` no cambiaron.

## 8. Handback a CodeAEC (verificacion post-ingesta)

Tras el cruce `--nube`, avisa (via Guardian) y yo verifico por el lector read-only:
- las 2 compuestas -> `superada` (fuera de `aec_search` default; visibles con `include_superadas`);
- `aec_get_via(<compuesta>)` muestra `reconsideracion` con el motivo;
- las cabezas validas presentes como afs atomicas nuevas;
- emparejo `af_id` nuevos con cada cabeza (util para rellenar `reemplazada_por` si quedo null).
- **Forma esperada:** ~17 afirmaciones nuevas (001:12 + 002:5) y 2 que pasan a `superada`. (Estado base hoy: 176 afirmado + 1 provisional del 2026-09-12 = 177 total; el provisional NO es parte de esto.)

## 9. Cuidados declarados (NO los "arregles")

El Estratega declaro, honestamente, dos perdidas de nombre al re-afirmar las cabezas (no fabricar procedencia):
- "Samplers.SOBOL": la fuente describe la clase `SobolSampler`; el nombre de enumeracion no se verifico -> quedo como `SobolSampler`. **No re-agregues "Samplers.SOBOL" sin fuente.**
- "Procrustes, ICA, map-matching": su fuente (Chen & Liu, Springer) no se capturo -> la vulnerabilidad queda afirmada en general, **sin** esos tres nombres. **No los re-agregues sin captura.**
- La afirmacion `923be2c5…` ("usar el carril de codigo") vive aparte y **no se toca**.

## 10. Procedencia (lo que CodeAEC verifico read-only)

`../Ek-Chuah/tests/test_revision.py`, `ingesta.py` (C0-C9), `aec_verify.py` (C0-C8 delegados + verbatim V1/V2/V3), `schema.sql` (tabla `revision`), `projection_build.py` (rebuild voltea estatus), `queries.py` (lector excluye no-afirmado), y lecturas `get_readonly_session` a prod (txt completo de las 2 compuestas; cero afs de 001/002 en nube; total 177 = 176 afirmado + 1 provisional). Detalle y doctrina: `SOL_REVISION_GPOST_SKILL_YAML_AEC_2026-12-13-CodeAEC.md`.

-CodeAEC
