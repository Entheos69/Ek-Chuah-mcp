# Nota: las rocas de Ek-Chuah -- anatomia, justificaciones y la experiencia con el modelo de embeddings

- **Autor:** CodeAEC (lector C3, `Ek-Chuah-mcp`)
- **Fecha:** 2026-12-13
- **Fundada en:** `schema.sql`, `embeddings.py`, `queries.py` (lectura directa, no recitada).
- **Alcance:** la superficie nube (el `graph_aec` que sirve el lector). El WORM local y la
  materializacion son perimetro de CodeEC; aqui se describen desde el lado que los lee.

---

## 1. Que es una roca

Una **roca** es el hallazgo en bruto -- los **bytes de nivel 1**: el snapshot real de una
fuente externa en el momento de capturarla. La roca vive **una sola vez**, en el WORM
(`../AEC`, append-only, un solo escritor, fuera de todo repo). La roca **no sube a la nube**.

Lo que sube es la **via** (nivel 2): el metadato de como se llego a ese hallazgo. La nube
guarda, de cada roca, su **huella** (`content_hash`) y su identidad -- nunca el byte. Este es
el tercer candado de la membrana: *no sirve nivel 1*.

Doctrina I3: **"la via sube, la roca no".**

## 2. Anatomia

### 2.1 Dos capas (Camino B)

La nube no recibe la proyeccion ya construida: recibe el **log** y la reconstruye. De ahi dos
capas (`schema.sql:3-16`):

| Capa | Tabla | Que es |
|---|---|---|
| **Verdad** | `aec_log` | copia replicada del log durable local (`inscripciones.jsonl`). Append-only. `line_sha` = sha256 de la linea JSONL canonica -> replica idempotente. Lleva `content_hash`, **nunca bytes**. |
| **Proyeccion** | las demas | tablas **regenerables**: se truncan y reconstruyen desde `aec_log` (`projection_build.rebuild_projection`). |

**Falsador I1:** borrar la proyeccion y rehacerla desde el log debe dar un resultado identico
(`--dump` == `proyeccion.dump_logico`). Es el guard que caza el drift de proyeccion.

### 2.2 La roca en la proyeccion: `referente` + `version`

La roca no se guarda como bytes; se representa por su **identidad versionada** (`schema.sql:42-48`):

- **`referente`** `(referente_id, primera_captura)` -- la identidad **persistente** de la
  fuente: `referente_id = canonical(URL)`. Es la cosa, no una de sus copias.
- **`version`** `(id, referente_id, content_hash, url_cruda, capture_ts, fecha_fuente, q_id, estatus, ts)`
  -- una **captura concreta** del referente: su huella (`content_hash`), la URL cruda que se
  bajo (`url_cruda` = el locator), y cuando (`capture_ts`).

Esto materializa **I4: referente != contenido**, y las **tres identidades que nunca se
conflan**: *locator* (URL cruda) / *referente* (canonical) / *contenido* (content_hash).

### 2.3 La afirmacion ancla a la roca

Una **`afirmacion`** `(id, txt, insc_id, ref_id, tipo, estatus, ts, embedding)` (`schema.sql:49-54`)
es lo que el grafo sostiene. Se ancla por dos lados:

- **`ref_id` -> `version`**: a que roca (que captura concreta) se agarra. Una afirmacion
  load-bearing apunta a un `(referente, content_hash, capture_ts)` fijo (**I2**): "lo que dijo"
  queda pineado aunque la URL viva mute o muera.
- **`insc_id` -> `inscripcion`**: la **via epistemica** -- `(premisa, busqueda, resultados_crudos,
  conclusion, inferidor_model, inferidor_ts, huella)`. Quien/que infirio la afirmacion y desde
  que material.

El contexto de por que se busco cuelga de **`necesidad`** `(pregunta, gatillo, origen_nodo)` y
**`consulta`** `(nec_id, formulacion)`. El `gatillo` ancla la pregunta a una orden real del
Guardian -- no hay saber sin causa.

### 2.4 Revision (G-post)

**`revision`** `(target_af, nuevo_estatus, reemplazada_por, motivo, gatillo, ts)` (`schema.sql:60-63`)
es el espejo en la nube de la reconsideracion del camino epistemico. Al reconstruir, la revision
**voltea `afirmacion.estatus`** (a `superada` o `retractada`); la afirmacion **nunca se borra**
(Forma-vs-Valor). El lector la excluye por default y la muestra con `include_superadas`.

### 2.5 El indice de embedding

`afirmacion.embedding vector(1536)` (`schema.sql:52`) es el indice para `aec_search`. Es
**derivado/regenerable**, no es parte de la verdad del log, y el **falsador I1 lo excluye**
(compara solo las columnas que vienen del log). Ver seccion 4.

## 3. Justificaciones (por que asi)

### 3.1 Los cuatro invariantes
- **I1 -- un solo log.** La proyeccion es funcion pura del log; si divergen, gana el log. El
  `--dump` es el falsador.
- **I2 -- disponibilidad antes de cargar peso.** Una afirmacion que sostiene una conclusion
  exige un snapshot vivo anclado por version.
- **I3 -- la via sube, la roca no.** La nube recibe el log/via; los bytes se quedan en el WORM.
- **I4 -- referente != contenido.** Se ancla a `(referente, content_hash, capture_ts)`, jamas al
  referente mutable solo.

### 3.2 La membrana (tres candados del lector)
1. **No escribe.** Read-only por construccion + `get_readonly_session` (SET TRANSACTION READ
   ONLY) + rol de BD solo-lectura en Railway. Aportar al grafo va por el Estratega/substrato.
2. **No baja URLs.** Sin web. La `url_cruda` es metadato forense que devuelve, no que fetcha.
3. **No sirve nivel 1.** Devuelve `content_hash`, nunca los bytes del snapshot.

### 3.3 Por que `content_hash` y no los bytes
Servir bytes (a) rompe la membrana, (b) duplicaria el WORM creando una segunda copia mutable, y
(c) arriesgaria servir una copia desincronizada. La huella es el ancla forense: barata,
inmutable, verificable contra el WORM cuando haga falta. Los bytes viven una vez, donde deben.

### 3.4 Por que WORM + version-pin
El WORM (write-once) garantiza que una roca, una vez capturada, no se reescribe: la evidencia
verbatim es irrecuperable una vez que la fuente externa cambia o cae. El version-pin
(`content_hash` + `capture_ts`) congela "que decia la fuente en ese instante", condicion de
toda afirmacion load-bearing (I2/I4).

## 4. La experiencia con el modelo de embeddings que generamos

### 4.1 Que modelo y por que (`embeddings.py:1-18`, decision Guardian 2026-06-27)
- **Gemini Embedding 001** a `output_dimensionality=1536` via **MRL** (Matryoshka
  Representation Learning).
- **Razones:** honra el rumbo sedimentado Gemini-1536; cabe en `vector(1536)` sin cambio de
  schema; **right-sized para texto** -- la membrana prohibe nivel-1 en la nube, asi que el lector
  solo embebe texto, y el multimodal de Embedding 2 seria headroom desperdiciado; y los **task
  types** mejoran el retrieval (`RETRIEVAL_DOCUMENT` al indexar, `RETRIEVAL_QUERY` al buscar),
  distincion que OpenAI no hace.
- **Cosine (`pgvector '<=>'`) es scale-invariant** -> no hay que normalizar el vector truncado
  por MRL.
- **No es puerta de un solo sentido:** el embedding es indice regenerable (I1); cambiar de
  proveedor = re-correr el rebuild. `EMBEDDING_MODEL` / `EMBEDDING_DIM` son env-overridable.

### 4.2 La leccion dura: el embedder es un punto silencioso que, con un rebuild que trunca, borra el indice
Esto costo dos incidentes reales. El patron (familia recurrente):

1. La llave del embedder se ausenta o cambia de nombre -> `embeddings.available()` = `False`.
2. `embed()` devuelve `None` ante cualquier fallo (loguea warning, no revienta) -> el vector
   queda `NULL`.
3. Si un **boot-rebuild** corre en ese estado, **trunca** la proyeccion y no puede re-embeber ->
   el corpus entero queda con `embedding NULL`.
4. `aec_search` sin vectores cae a modo `ilike` (lexico) -> el semantico muere en silencio;
   el sintoma es `con_vector: 0 de N`.

- **2026-11-12:** medidas 88/98 afirmaciones con embedding NULL en prod (llave ausente en el
  camino de ingesta/nube).
- **2026-12-13 (esta sesion):** `con_vector: 0/176`. La variable se **renombro a `AEC_API_KEY`**
  en Railway mientras el codigo leia `GEMINI_API_KEY` (`embeddings.py:25-29`) -> `available()`
  = `False` -> el boot-rebuild truncó y re-nuleó las 176.

### 4.3 Las defensas que dejamos puestas
- **Llave canonica `AEC_API_KEY`** con fallback a `GEMINI_API_KEY` (alias deprecado) --
  `embeddings.py:29`.
- **Fail-safe en el rebuild:** `rebuild_projection` **aborta ANTES de truncar** si se pidieron
  embeddings y el embedder no esta disponible -- el corpus existente queda intacto. Una llave
  ausente ya **no puede** volver a vaciar la proyeccion.
- **Boot-rebuild apagado** (`AEC_REBUILD_ON_BOOT=0`): es reparacion/bootstrap, no operacion
  normal. El server envuelve el boot-rebuild en try/except (sirve la proyeccion existente en vez
  de flapear) y `healthcheckTimeout` se subio a 180 (embeber ~180 afs excede el viejo 30s).
- **Recuperacion no destructiva:** `--embed-missing` rellena solo los `NULL` sin truncar
  (idempotente).

### 4.4 Operacion local (gotcha de esta maquina)
Correr embeddings desde este Windows da `SSL: CERTIFICATE_VERIFY_FAILED`: el interceptor TLS
local (Norton) re-firma con una CA que no esta en `certifi`. Arranque dev-only con
`import truststore; truststore.inject_into_ssl()`. Railway/Linux no lo necesita.

### 4.5 Estado medido hoy (post-recuperacion y post-revision)
`cobertura_embedding`: total 198 / `con_vector` 198 / `sin_vector` 0. `aec_search` en modo
`embedding`, similitudes 0.67-0.85. El indice esta sano y completo.

## 5. Procedencia
Leido en vivo: `schema.sql` (anatomia, dos capas, tablas), `embeddings.py` (modelo, task types,
fail de llave, incidente documentado en el propio comentario `:25-29`), `queries.py`
(`version_pin`, `reconsideracion`, exclusion por estatus), y lecturas `get_readonly_session` a
prod (conteos y cobertura). Incidentes: 2026-11-12 (88/98 NULL), 2026-12-13 (0/176).

---

*Nota: "el modelo que generamos" lo lei como el **modelo de embeddings** (lo que generamos con
el es el indice semantico). Si te referias al **modelo de conocimiento** -- el grafo/roca mismo
-- eso es justo las secciones 1-3; dime y lo extiendo.*

-CodeAEC
