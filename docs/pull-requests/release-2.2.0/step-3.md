# [release-2.2.0] Paso 3: `/audit pr` sobre el checkout del PR

- **Rama:** `release-2.2.0-step-3`
- **Rama Destino (Sub-PR):** `release-2.2.0`
- **PR Principal:** `release-2.2.0` $\rightarrow$ `main`
- **Documento de Decisiones:** `docs/decisions/release-2.2.0/business-rules.md`

---

## 1. Resumen del Paso
`/audit pr <num>` revisa un PR abierto del mismo repo sobre un checkout separado de su cabeza, sin hooks de git, solo cuando lo comprueba: lista completa de rutas, nada de configuración de Claude Code, nada ignorado aquí y `HEAD` igual a `headRefOid`. Si no, lee desde GitHub como antes y dice por qué. Los tests que el PR cambia corren solo con el sí del usuario, y la sesión vuelve a la rama original antes del borrador. `code-reviewer` lee el checkout solo con la entrada `checkout: <sha>`. Es el cambio del origen con los nombres de stepwise, más tres arreglos que el usuario eligió en la revisión. Cubre CA-20 a CA-23 y CA-30; CA-29 lo corre `/regression`.

## 2. Qué se hizo (Detalle de Cambios)
- `plugins/stepwise/skills/audit/SKILL.md`: la descripción nombra el checkout; §0.1 hace que `pr` exija `Tests (step)` y `Traceability`; §3 se reescribe: dónde se lee el código, rutas del PR con `pulls/<num>/files --paginate`, las condiciones y los pasos del checkout, el ADR, el review con `checkout: <sha>`, los tests del PR con el sí del usuario, el borrador, la vuelta a la rama original, la publicación y el reporte.
- `plugins/stepwise/agents/code-reviewer.md`: la entrada opcional `checkout: <sha>` en la descripción, la entrada y §2; sin ella, lee desde GitHub como antes.
- `docs/decisions/release-2.2.0/business-rules.md`: la regla 2 registra los tres arreglos de la revisión (R1 a R3).

## 3. Decisiones Específicas del Paso
| Decisión | Justificación / Por qué |
|---|---|
| Las rutas del PR salen una línea por archivo y el corte se mide sin contar los nombres anteriores. | Elección del usuario en la revisión (R1): una lista cortada con renombrados no pasa por completa; queda en la regla 2. |
| Las rutas ignoradas también se buscan entre los archivos que el `switch` cambia entre `HEAD` y `headRefOid`. | Elección del usuario en la revisión (R2): la rama actual puede diferir de la base del PR; queda en la regla 2. |
| El ADR del PR se copia fuera del repo también con checkout. | Elección del usuario en la revisión (R3): después de volver a la rama original la ruta local ya no es la del PR; queda en la regla 2. |
| La descripción de la skill nombra el checkout en este paso. | Describe el comportamiento de este paso; el paso 4 le agrega el seguimiento. |

## Pruebas
- **Tests del paso (`Tests (step)`):** `python3 -m unittest tests/test_shared_blocks.py tests/test_full_suite_owner.py tests/test_path_lengths.py tests/test_plugin_version.py`: 41 total, 0 failed, 0 errors, 0 skipped, en 7.089s.
- **Migrations check:** `none`.
- **Lint/format:** `none`.
- **Type check:** `none`.
- **Alineación del plugin:** Plugin: no habilitado; Marketplace: no declarado.
- **Intentos:** 0.
- **Arreglos:** ninguno.
- **Fallos preexistentes que se dejaron:** ninguno.
- **Verificación manual:** 5 CA, 5 ok, 0 pendientes de confirmar por el usuario, 0 después del merge (ver abajo).
- **Corrida en `/close`:** la huella cambió (arreglos de la revisión).
- **Huella:** sha256:e4334ac8707931c5020ef2f4f786d2c43227be653afa6834f754e0eedb7551e3

### Tests del paso
- `tests/test_shared_blocks.py`
- `tests/test_full_suite_owner.py`
- `tests/test_path_lengths.py`
- `tests/test_plugin_version.py`

### Verificación manual
- **CA-20:** `pr <num>` lee `## Project commands` antes de cualquier checkout, toma las rutas del PR con la API paginada y solo hace checkout bajo las condiciones del ADR.
  - Pasos: 1. Leer `plugins/stepwise/skills/audit/SKILL.md:18` (§0.1). 2. Leer `:126-131` (dónde se lee el código y el paso 1 de §3). 3. Leer `:132` (condiciones del checkout) y `:133-134` (árbol limpio y rutas ignoradas).
  - Esperado: `pr` exige `Decision docs`, `Tests (step)` y `Traceability`, leídos antes del checkout; las rutas salen de `pulls/<num>/files --paginate` con el nombre anterior de un renombrado; solo hay checkout con el PR abierto, del mismo repo, sin `.claude/` en ningún nivel, `.mcp.json`, ningún `CLAUDE.md` ni `CLAUDE.local.md`, con la lista completa (`changedFiles`), sin rutas ignoradas localmente y sin cambios en archivos con seguimiento.
  - Obtenido: `:18` dice "`pr` needs `Decision docs`, `Tests (step)` and `Traceability`, read before any checkout (section 3.2)"; `:126` repite que `## Project commands` se lee una vez, antes de cualquier checkout; `:131` usa `gh api "repos/<owner>/<repo>/pulls/<num>/files" --paginate` con una línea por archivo (`.filename` y, tras un tab, `.previous_filename`), descarta `gh pr view --json files` y compara `changedFiles` con el número de líneas, sin contar los nombres anteriores (arreglo de la revisión, R1); `:132` exige `state` `OPEN`, `isCrossRepository` `false`, la lista completa y ninguna ruta de `.claude/` (a cualquier nivel), `.mcp.json`, `CLAUDE.md` ni `CLAUDE.local.md`; `:133` exige `git status --short --untracked-files=no` vacío y se detiene sin `stash`, `reset` ni worktree; `:134` descarta el checkout si `git ls-files --others --ignored --exclude-standard` imprime alguna ruta del PR, y `:136` repite esa comprobación sobre `git diff --name-only --no-renames HEAD <headRefOid>`, los archivos que el `switch` cambia aunque no estén en el PR (R2); `:141` copia el ADR fuera del repo también con checkout (R3).
  - Ejecutó: Claude
- **CA-21:** el checkout se hace con `fetch` y comparación de SHA, separado y sin hooks; se vuelve a la rama original antes del borrador.
  - Pasos: 1. Leer `plugins/stepwise/skills/audit/SKILL.md:135-140` (pasos 2.3 a 2.6 y la nota). 2. Leer `:152` (paso 7).
  - Esperado: `git fetch origin <headRefName>`, y solo si `origin/<headRefName>` es `headRefOid`, `git -c core.hooksPath=<ruta sin hooks> switch --detach <headRefOid>`; lee local solo si `HEAD` es `headRefOid`; con el árbol sucio se detiene; ante cualquier otra falla vuelve y lee desde GitHub, diciendo por qué; vuelve a la rama original antes del borrador; nunca `stash`, `reset`, `--force`, commit ni push.
  - Obtenido: `:135` guarda la rama original (o el SHA si está separada) y avisa antes de cambiar; `:136` hace `git fetch origin <headRefName>` y exige `git rev-parse origin/<headRefName>` igual a `headRefOid`, si no, sigue desde GitHub, y con el mismo SHA no cambia de rama si algún archivo que el `switch` cambia está ignorado aquí (R2); `:137` hace `git -c core.hooksPath="<no-hooks>" switch --detach <headRefOid>` con `<no-hooks>` fuera del repo y prohíbe `--force`, `reset`, `stash`, commit y push; `:138` exige `git rev-parse HEAD` igual a `headRefOid` y, si falla, vuelve (paso 7) y lee desde GitHub; `:140` dice que el paso 7 corre antes del borrador y antes de detenerse; `:152` vuelve con el mismo `core.hooksPath` y, si falla, se detiene sin `--force`, `stash` ni `reset`.
  - Ejecutó: Claude
- **CA-22:** con el checkout comprobado, los tests que el PR cambia corren solo con el sí del usuario, con `stepwise:test-runner`.
  - Pasos: 1. Leer `plugins/stepwise/skills/audit/SKILL.md:143-148` (paso 5).
  - Esperado: lista los archivos de test que el PR cambia y solo con el sí del usuario los corre con `stepwise:test-runner step` (bloque `test-runner-foreground`), no si el `Tests (step)` del checkout difiere del de la sesión; cada fallo es un `blocker`.
  - Obtenido: `:143` limita el paso a `checkout` y `Tests (step)` distinto de `none`; `:144` lista los archivos de test que el PR agrega o modifica (sin borrados ni nombres anteriores); `:145` compara siempre la línea `Tests (step)` del `CLAUDE.md` del checkout con la de §0.1 y, si difieren, no corre; `:146` pregunta mostrando la lista exacta y lo que ejecuta; `:147` corre `stepwise:test-runner step <those paths>` con el bloque `<!-- shared:test-runner-foreground -->` y cada fallo es un `blocker`; `:148` dice qué pasa con un no y que solo corrieron esos archivos. `tests/test_shared_blocks.py` pasa con el bloque nuevo.
  - Ejecutó: Claude
- **CA-23:** `code-reviewer` lee el checkout local solo con la línea `checkout: <sha>`.
  - Pasos: 1. Leer `plugins/stepwise/agents/code-reviewer.md:3` (descripción). 2. Leer `:26` (entrada) y `:29` (regla de lectura). 3. Leer `:38-40` (§2).
  - Esperado: con scope `PR` y `checkout: <sha>` lee el checkout local con Read, Grep y Glob; sin esa línea, solo desde GitHub, como hoy; nunca hace `fetch` ni `checkout`.
  - Obtenido: `:3` agrega la entrada opcional "checkout: <sha>" para un PR; `:26` la define (la pone y la comprueba solo quien llama); `:29` dice que sin la línea lee desde GitHub, con ella lee los archivos locales con Read, y en ambos casos "never `fetch` or `checkout` the PR yourself"; `:38` lee el repositorio con Read, Grep y Glob como para un paso (la rama base, con `gh api`); `:40` conserva la regla de hoy para "scope `PR` and no `checkout` line". La lista de Bash de sólo lectura (`:18`) sigue prohibiendo `git fetch`, `checkout` y `switch`.
  - Ejecutó: Claude
- **CA-30:** el diff del paso no trae ninguno de los términos de la regla 1 (también rutas locales con `/`).
  - Pasos: 1. Desde la raíz, juntar `git diff release-2.2.0`. 2. Buscar sin distinguir mayúsculas, en las líneas agregadas, la lista de términos de la regla 1 (en la memoria privada de Claude), más el nombre del plugin de origen, las referencias a rondas o reglas del origen (`R<n> of`, `round <n>`, `rule <n>`, `ronda <n>`, `regla <n>`) y "ADR `". 3. Comparar `SKILL.md` y `code-reviewer.md` con los del origen en esa versión, con el nombre del plugin cambiado.
  - Esperado: ningún término; un hallazgo es un `blocker`.
  - Obtenido: `grep` sin términos del origen. La única coincidencia es `<session scratchpad>/no-hooks` en `SKILL.md:137`, un marcador genérico de la sesión de Claude Code (stepwise ya usa "the session's scratchpad" en la misma skill), no una ruta local. Los dos archivos son iguales a los del origen con `stepwise` en lugar del nombre del plugin de origen, salvo `SKILL.md:131`, `:136` y `:141`, los tres arreglos que el usuario eligió en la revisión (R1 a R3), registrados en la regla 2. El grep se repitió después de los arreglos, con el mismo resultado.
  - Ejecutó: Claude

## Code review
`stepwise:code-reviewer` sobre el diff local del paso: **0 bloqueantes, 3 sugerencias y 0 preguntas.** El usuario eligió arreglar las tres.

| id | Tipo | Hallazgo | Resultado |
|---|---|---|---|
| R1 | suggestion | `SKILL.md:131`: las rutas del PR salen en una lista plana con los nombres anteriores, y el corte se mide contra "el número de rutas `filename`"; contando todas las líneas, una lista cortada con renombrados puede pasar por completa y dejar sin revisar rutas de `.claude/` o `CLAUDE.md`. | Arreglado: una línea por archivo (`@tsv` con `filename` y `previous_filename`), y `changedFiles` se compara con el número de líneas, sin contar los nombres anteriores. Regla 2 del ADR actualizada. |
| R2 | suggestion | `SKILL.md:134`: las rutas ignoradas se buscan solo entre las del PR, pero el `switch` parte de la rama actual, que puede diferir de la base, y sobrescribe sin aviso un archivo ignorado que solo cambia por eso. | Arreglado: `:136`, con el mismo SHA, repite la búsqueda sobre `git diff --name-only --no-renames HEAD <headRefOid>`; con alguna, no hay `switch`. Regla 2 del ADR actualizada. |
| R3 | suggestion | `SKILL.md:129`/`:141`: con checkout se pasaba la ruta local del ADR, que después del paso 7 es la versión de la rama actual o nada. | Arreglado: `:141` guarda el ADR fuera del repo con Write en los dos casos y pasa esa ruta. Regla 2 del ADR actualizada. |

- **Pasada sobre los arreglos:** R1, R2 y R3 `fixed`.
- **Deuda:** ninguna.
- **Huella:** sha256:e4334ac8707931c5020ef2f4f786d2c43227be653afa6834f754e0eedb7551e3

## Checklist del Paso
- [x] Código implementado según los CA del paso en el ADR.
- [x] Tests del paso creados, listados en "Tests del paso" y en verde (o fallos preexistentes registrados con la decisión del usuario). La suite completa la corre `/regression`.
- [x] Code review sin `blocker` abierto.
- [x] Verificaciones `después del merge` agregadas al checklist del PR principal (o ninguna).
- [x] Trazabilidad registrada en `docs/pull-requests/release-2.2.0/step-3.md`.
