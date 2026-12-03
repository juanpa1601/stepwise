# [release-2.2.0] Paso 4: seguimiento de reviews y publicación

- **Rama:** `release-2.2.0-step-4`
- **Rama Destino (Sub-PR):** `release-2.2.0`
- **PR Principal:** `release-2.2.0` $\rightarrow$ `main`
- **Documento de Decisiones:** `docs/decisions/release-2.2.0/business-rules.md`

---

## 1. Resumen del Paso
`/audit pr <num>` hace seguimiento de un review publicado. Los reviews nuevos llevan ids estables (`R<n> · <tipo>` en cada comentario inline, todos los hallazgos en el resumen) y el marcador oculto `<!-- stepwise:audit-pr -->`. En un PR con un review así (o uno que el usuario elige y que enumera hallazgos con `path:line`), solo lee: ubica cada hallazgo por contenido, toma los commits por ancestría y lo marca `resuelto en`, `abierto` o `no se puede determinar`, con el tiempo en rojo inferido y `no verificado con CI`. Con aprobación edita el review propio con `PUT` o comenta en un review ajeno. Documenta el checkout y el seguimiento en los README y el CHANGELOG, y la versión `2.2.0` en el README del plugin. Es el cambio del origen con los nombres de stepwise, más los arreglos de la revisión. Cubre CA-24 a CA-27 y CA-30; CA-28 queda pendiente del usuario (decidió mergear igual) y CA-29 lo corre `/regression`.

## 2. Qué se hizo (Detalle de Cambios)
- `plugins/stepwise/skills/audit/SKILL.md`: la descripción; las reglas de arriba (`PUT` sin aprobación, `PUT --input` para editar un review); §3 lee `mergedAt`, `mergeCommit` y los reviews publicados antes del checkout, numera los hallazgos `R<n> · <tipo>`, lista todos en el resumen y lo cierra con el marcador; §4 nueva: seguimiento, estados, tiempo en rojo, borrador entre los marcadores `stepwise:audit-followup` y publicación con `PUT` o comentario.
- `plugins/stepwise/README.md:12`, `:23`, `:24` y `:88`: la entrada `checkout: <sha>`, el checkout de `pr <num>`, el seguimiento y la versión `2.2.0`.
- `README.md:18`: la fila de `/audit`.
- `CHANGELOG.md`: dos viñetas `Added` en `[Unreleased]`, el checkout y el seguimiento de `/audit pr`.
- `docs/decisions/release-2.2.0/business-rules.md`: la regla 2 registra los arreglos de la revisión de este paso.

## 3. Decisiones Específicas del Paso
| Decisión | Justificación / Por qué |
|---|---|
| En un PR mergeado, los commits del PR posteriores al review (de `pulls/<num>/commits`) cuentan antes que los posteriores al merge. | Elección del usuario en la revisión (R1): un hallazgo corregido dentro del PR ya no queda `no se puede determinar`, también con squash o rebase; queda en la regla 2. |
| `#<p>` para el PR que resolvió, `mergedAt` y `R<k>` definido en la §4. | Elección del usuario en la revisión (R2, R3): los placeholders ya no se pisan y el campo coincide con el comando. |
| Se mergea con CA-28 pendiente. | Decisión del usuario en `/close` (2026-12-03): queda en el checklist del PR principal y `/regression` no lo saca de draft hasta confirmarla. |
| `[Unreleased]` no se renombra en este paso. | Regla 10: se renombra al publicar, después de `/regression`, como en `2.1.0`. |

## Pruebas
- **Tests del paso (`Tests (step)`):** `python3 -m unittest tests/test_shared_blocks.py tests/test_full_suite_owner.py tests/test_path_lengths.py tests/test_plugin_version.py`: 41 total, 0 failed, 0 errors, 0 skipped, en 7.751s.
- **Migrations check:** `none`.
- **Lint/format:** `none`.
- **Type check:** `none`.
- **Alineación del plugin:** Plugin: no habilitado; Marketplace: no declarado.
- **Intentos:** 0.
- **Arreglos:** ninguno.
- **Fallos preexistentes que se dejaron:** ninguno.
- **Verificación manual:** 6 CA, 5 ok, 1 pendiente de confirmar por el usuario (CA-28), 0 después del merge (ver abajo).
- **Corrida en `/close`:** la huella cambió (arreglos de la revisión).
- **Huella:** sha256:c52984b72786ab6ab78c014b0c29ba4b7151846e71dfab809a80e9f7ef649815

### Tests del paso
- `tests/test_shared_blocks.py`
- `tests/test_full_suite_owner.py`
- `tests/test_path_lengths.py`
- `tests/test_plugin_version.py`

### Verificación manual
- **CA-24:** un review nuevo de `pr <num>` lleva ids `R<n> · <tipo>` en cada comentario inline, el resumen lista todos los hallazgos y termina con `<!-- stepwise:audit-pr -->`.
  - Pasos: 1. Leer `plugins/stepwise/skills/audit/SKILL.md:155-158` (paso 6 de §3). 2. Leer `:161` (paso 9).
  - Esperado: cada comentario inline empieza con `R<n> · <tipo>`, el resumen lista todos los hallazgos y termina con `<!-- stepwise:audit-pr -->`.
  - Obtenido: `:155` conserva el id `R<n>` que da `code-reviewer` y numera a continuación los fallos de tests del paso 5; `:156` hace que cada comentario inline empiece con `R<n> · <type>` (`blocker`, `suggestion` o `question`); `:157` lista **todos** los hallazgos en el resumen, uno por línea como `R<n> · <type> · <path>:<line> · <one line>`; `:158` termina el resumen con `<!-- stepwise:audit-pr -->`; `:161` publica el cuerpo "with the marker".
  - Ejecutó: Claude
- **CA-25:** en un PR con un review con ese marcador (o uno que el usuario elige que enumera hallazgos con `path:line`), `pr <num>` solo hace seguimiento.
  - Pasos: 1. Leer `plugins/stepwise/skills/audit/SKILL.md:131-136` (paso 1 de §3). 2. Leer `:164-182` (§4, ítems 1 a 5).
  - Esperado: solo seguimiento, sin `code-reviewer` ni tests; ubica cada hallazgo por contenido (`baseRefName` si está mergeado, `headRefOid` si está abierto), los commits posteriores por ancestría (`compare`), y lo marca `resuelto en #<n> (<fecha>)`, `resuelto en <sha>`, `abierto` o `no se puede determinar`; a un `blocker` de tests fallando de un PR mergeado le agrega el tiempo en rojo, con `no verificado con CI`.
  - Obtenido: `:131` pide además `mergedAt` y `mergeCommit`; `:133-136` lee los reviews publicados: con el marcador, solo seguimiento (y pregunta cuál si hay varios); sin él, ofrece seguir uno que enumere hallazgos con `path:line`, o hacer uno nuevo; sin ninguno, review nuevo. `:166` dice que §4 solo lee: ni `code-reviewer`, ni `test-runner`, ni ADR, y un PR cerrado sin merge no tiene nada que seguir. `:168-170` toma los hallazgos (ignora un seguimiento anterior entre los marcadores `stepwise:audit-followup`); `:171-174` compara con `baseRefName` (mergeado) o `headRefOid` (abierto) y toma los commits posteriores por ancestría con `compare`, nunca por fecha; en un PR mergeado cuenta primero los commits del PR posteriores al review, antes del merge (los de `pulls/<num>/commits` que siguen al `commit_id` del review, que GitHub conserva también tras un squash o un rebase; filtrados por la ruta y, en un `blocker` de tests, también por el archivo de test y el módulo; ninguno si el `commit_id` no está en la lista, un force push), arreglo de la revisión (R1); `:175` ubica por contenido; `:176-179` usa las etiquetas exactas `resuelto en #<p> (<YYYY-MM-DD>)`, `resuelto en <short sha>`, `abierto` y `no se puede determinar` (nunca `resuelto` sin las dos condiciones), con `#<p>` para el PR que lo resolvió y `mergedAt` como el campo del comando (R2, R3); `:180-182` agrega el tiempo en rojo solo a un `blocker` de tests de un PR mergeado, con `no verificado con CI`, define `R<k>` y no agrega tiempo si se resolvió antes del merge.
  - Ejecutó: Claude
- **CA-26:** el seguimiento se publica con aprobación editando el review propio con `PUT … --input`, o comentando en el PR si el review es de otra persona.
  - Pasos: 1. Leer `plugins/stepwise/skills/audit/SKILL.md:12` y `:14` (reglas de arriba). 2. Leer `:183-194` (§4, ítems 6 a 9).
  - Esperado: edita el review propio con `gh api -X PUT … --input <archivo>` (la sección entre `<!-- stepwise:audit-followup -->` y `<!-- /stepwise:audit-followup -->`) o, si es de otra persona, comenta en el PR con su link.
  - Obtenido: `:12` agrega `POST` y `PUT` a lo que no se publica sin aprobación; `:14` agrega `gh api -X PUT <endpoint> --input <file>` para editar un review (sección 4.8); `:185-188` arma la sección entre `<!-- stepwise:audit-followup -->` y `<!-- /stepwise:audit-followup -->`; `:190` vuelve a la rama original antes del borrador; `:191-192` compara `user.login` con `gh api user -q .login` y, si el review es propio, reemplaza la sección entre los marcadores (o la agrega), muestra el cuerpo completo y corre `gh api -X PUT repos/<owner>/<repo>/pulls/<num>/reviews/<id> --input <file>`; `:193` propone, para un review ajeno, un comentario general con `Seguimiento de <html_url>` vía `issues/<num>/comments --input`; `:194` reporta `seguimiento no publicado` si no se publica.
  - Ejecutó: Claude
- **CA-27:** la documentación describe el checkout, la entrada `checkout: <sha>` y el seguimiento, con la versión `2.2.0` y las viñetas `Added` de `/audit pr`.
  - Pasos: 1. Leer `plugins/stepwise/README.md:12`, `:23`, `:24` y `:88`. 2. Leer `README.md:18`. 3. Leer `[Unreleased]` de `CHANGELOG.md`.
  - Esperado: describen el checkout, la entrada `checkout: <sha>` y el seguimiento, y `[Unreleased]` trae las viñetas `Added` de `/audit pr`.
  - Obtenido: `plugins/stepwise/README.md:12` dice que `code-reviewer` lee el checkout local solo con la línea `checkout: <sha>` que pasa `/audit pr` después de comprobarlo; `:23` describe las condiciones del checkout (también las rutas ignoradas entre los archivos que cambia el `switch`), el `switch --detach` sin hooks, los tests con el sí del usuario, la vuelta a la rama original, los ids `R<n> · <type>` y el marcador `<!-- stepwise:audit-pr -->`; `:24` describe el seguimiento, sus estados, el tiempo en rojo con `no verificado con CI` y el `PUT` entre los marcadores `stepwise:audit-followup`; `:88` dice `2.2.0`. `README.md:18` agrega a la fila de `/audit` el checkout, los ids `R<n>` y el seguimiento con `PUT`. `CHANGELOG.md:9-10` trae las dos viñetas `Added` de `/audit pr` (checkout y seguimiento). La viñeta de `pr <num>` que cita el CA (`:23`) quedó en dos: `:23` (review nuevo) y `:24` (seguimiento).
  - Ejecutó: Claude
- **CA-28:** sesión real de `/stepwise:audit pr` sobre un PR abierto de un repo desechable, y un segundo `/stepwise:audit pr` que solo hace seguimiento.
  - Pasos: 1. En un repo desechable de GitHub con un `CLAUDE.md` con `## Project commands` (`Tests (step)`, `Decision docs`, `Traceability`), abrir un PR del mismo repo que cambie un archivo de test. 2. Abrir Claude Code en ese repo con esta versión del plugin: `claude --plugin-dir <ruta a esta copia de stepwise>/plugins/stepwise` (desde la rama `release-2.2.0-step-4`, o `release-2.2.0` después del merge). 3. Escribir `/stepwise:audit pr <num>`: debe avisar la rama original, hacer el checkout separado, preguntar antes de correr el test, volver a la rama original y mostrar el borrador con ids `R<n> · <tipo>` y el marcador; aprobar y publicar con `COMMENT`. 4. Hacer un commit en el PR que corrija uno de los hallazgos y hacer push. 5. Escribir de nuevo `/stepwise:audit pr <num>`: debe hacer solo el seguimiento y marcar ese hallazgo `resuelto en <sha>`; aprobar y publicar. 6. Pasar el link del review y lo que mostró cada corrida.
  - Esperado: hace el checkout separado, pregunta antes de correr el test, vuelve a la rama original y publica (con aprobación) un review con ids y marcador; el segundo `/stepwise:audit pr <num>` hace solo el seguimiento y marca el hallazgo corregido `resuelto en <sha>`.
  - Obtenido: pendiente de confirmar por el usuario. El usuario decidió en `/close` (2026-12-03) mergear el paso igual; queda en el checklist del PR principal y `/regression` no lo saca de draft hasta que se confirme.
  - Ejecutó: pendiente
- **CA-30:** el diff del paso no trae ninguno de los términos de la regla 1 (también rutas locales con `/`).
  - Pasos: 1. Desde la raíz, registrar los archivos nuevos con `git add -N .` y juntar `git diff release-2.2.0`. 2. Buscar sin distinguir mayúsculas, en las líneas agregadas, la lista de términos de la regla 1 (en la memoria privada de Claude), más el nombre del plugin de origen, las referencias a rondas o reglas del origen (`R<n> of`, `round <n>`, `rule <n>`, `ronda <n>`, `regla <n>`) y "ADR `". 3. Comparar `SKILL.md` y `code-reviewer.md` con los del origen en su versión final, con el nombre del plugin cambiado.
  - Esperado: ningún término; un hallazgo es un `blocker`.
  - Obtenido: `grep` sin términos del origen. Las coincidencias son genéricas: "the session's scratchpad" en `SKILL.md:14`, texto que ya estaba en esa línea, y en esta trazabilidad las citas de la regla 1 de este ADR. `code-reviewer.md` es igual al del origen; `SKILL.md` también, salvo `:131`, `:141` y `:146`, los tres arreglos del paso 3, y `:172`, `:177` y `:181`, los arreglos de la revisión de este paso (regla 2). El grep se repitió después de los arreglos, con el mismo resultado. Los marcadores son `<!-- stepwise:audit-pr -->` y `<!-- stepwise:audit-followup -->`. El README del plugin, el README raíz y el CHANGELOG no citan ADR, PR ni rutas del origen.
  - Ejecutó: Claude

## Code review
`stepwise:code-reviewer` sobre el diff local del paso: **0 bloqueantes, 4 sugerencias y 0 preguntas.** El usuario eligió arreglar las cuatro y mergear con CA-28 pendiente.

| id | Tipo | Hallazgo | Resultado |
|---|---|---|---|
| R1 | suggestion | `SKILL.md:172`: en un PR mergeado solo contaban los commits posteriores al merge; un hallazgo corregido dentro del PR antes del merge terminaba en `no se puede determinar`. | Arreglado (tres intentos, ver abajo): los commits anteriores al merge salen de `pulls/<num>/commits`, los que siguen al `commit_id` del review y tocan la ruta (en un `blocker` de tests, también el test y el módulo); ninguno si el `commit_id` no está (force push). `:177` los marca `resuelto en <short sha>` y `:181` no agrega tiempo en rojo. Regla 2 del ADR actualizada. |
| R2 | suggestion | `SKILL.md:181`: `según R<k>` sin definir, y `<n>` usado a la vez para el id `R<n>` y el PR `#<n>`. | Arreglado: el PR que resolvió es `#<p>` en `:172`, `:177` y `:181`, y `R<k>` se define como el id de ese `blocker`. |
| R3 | suggestion | `SKILL.md:177` y `:181` decían `merged_at`; el comando de `:172` devuelve `mergedAt`. | Arreglado: `mergedAt`. |
| R4 | suggestion | `step-4.md`: los Pasos de CA-25 citaban `:164-181`; el ítem 5 termina en `:182`. | Arreglado: `:164-182`. |

- **Pasada sobre los arreglos:** R2, R3 y R4 `fixed`. R1 salió con un `blocker`: con squash o rebase, un hallazgo corregido dentro del PR seguía en `no se puede determinar`, y la regla del `blocker` de tests no cubría los commits anteriores al merge. El usuario pidió arreglarlo y revisarlo otra vez. El segundo arreglo (comparar con el código en `mergeCommit.oid` con `diverged`) salió con otro `blocker`: un `blocker` de tests corregido solo en el módulo quedaba `abierto` con tiempo en rojo. El usuario eligió `pulls/<num>/commits` y una pasada más: R1 `fixed`.
- **Deuda:** un caso que la última pasada señaló sin bloquear: si el PR tiene más de 250 commits y el `commit_id` del review queda fuera de la lista, se trata como un force push (`no se puede determinar` con una razón inexacta, nunca un `resuelto` falso); la skill avisa cuando la lista llega a 250.
- **Huella:** sha256:c52984b72786ab6ab78c014b0c29ba4b7151846e71dfab809a80e9f7ef649815

## Checklist del Paso
- [x] Código implementado según los CA del paso en el ADR.
- [x] Tests del paso creados, listados en "Tests del paso" y en verde (o fallos preexistentes registrados con la decisión del usuario). La suite completa la corre `/regression`.
- [x] Code review sin `blocker` abierto.
- [x] Verificaciones `después del merge` agregadas al checklist del PR principal (o ninguna).
- [x] Trazabilidad registrada en `docs/pull-requests/release-2.2.0/step-4.md`.
