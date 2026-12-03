# [release-2.2.0] Paso 2: Vitest, Playwright y documentación de los runners

- **Rama:** `release-2.2.0-step-2`
- **Rama Destino (Sub-PR):** `release-2.2.0`
- **PR Principal:** `release-2.2.0` $\rightarrow$ `main`
- **Documento de Decisiones:** `docs/decisions/release-2.2.0/business-rules.md`

---

## 1. Resumen del Paso
`scripts/run_tests.py` lee los resúmenes de Vitest (reporter por defecto) y Playwright (reporter `list`): `Totals:` y `Failures:` salen llenos, con `todo` y `did not run` como saltados, `interrupted` como fallido, los errores no manejados y fuera de un test como errores, y la nota de los flaky. Es el cambio del origen con los nombres de stepwise, conservando lo propio de stepwise (reglas 2 y 3), con fixtures reales idénticos (regla 4). Documenta los tres runners nuevos, el shell desde `git` y la unidad en mayúscula en el README del plugin, el docstring, el Anexo B de la plantilla y el CHANGELOG. Cubre CA-9 a CA-18 y CA-30; CA-19 queda pendiente del usuario (decidió mergear igual) y CA-29 lo corre `/regression`.

## 2. Qué se hizo (Detalle de Cambios)
- `plugins/stepwise/scripts/run_tests.py`: regex de Vitest y Playwright, `vitest_failures`, `playwright_failures`, `playwright_summary`, sus ramas en `summaries()`, `Summary.flaky`, `n/a` sin tiempo, el tiempo medido para un solo comando y la nota de flaky en `report`; el docstring del módulo como lista de runners.
- `plugins/stepwise/scripts/tests/test_run_tests.py`: `VitestTests` (9 tests, CA-9 a CA-12) y `PlaywrightTests` (12 tests, CA-13 a CA-17); el docstring nombra las versiones de Vitest y Playwright de las capturas.
- `plugins/stepwise/scripts/tests/fixtures/vitest_*.txt` (5) y `playwright_*.txt` (6) (nuevos): capturas reales, idénticas a las del origen.
- `plugins/stepwise/README.md:45`, `:47`, `:48` y `:84`: el shell desde `git`, la unidad en mayúscula, los tres runners, el modo genérico y los fixtures.
- `docs/migration-template.md:184`: "Desde `2.2.0`" en el caso 1 del Anexo B.
- `CHANGELOG.md`: `### Added` en `[Unreleased]` con los runners (incluye Flutter, del paso 1).
- `docs/decisions/release-2.2.0/business-rules.md`: CA-9 dice que `Duration` sale como lo imprime Vitest (R1).

## 3. Decisiones Específicas del Paso
| Decisión | Justificación / Por qué |
|---|---|
| El tiempo de Vitest sale como lo imprime (`985ms` o `1.67s`), no en segundos. | Elección del usuario en la revisión (R1): comportamiento del origen; se corrigió el texto de CA-9. |
| El modo genérico del README sigue nombrando `flutter test` para sus otros reporters. | Elección del usuario en la revisión (R3): es más preciso; queda anotado en CA-18. |
| Se mergea con CA-19 pendiente. | Decisión del usuario en `/close`: queda en el checklist del PR principal y `/regression` no lo saca de draft hasta confirmarla. |
| La viñeta `Added` de Flutter va en este paso, junto con Vitest y Playwright. | El ADR deja la viñeta `Added` de los runners para el paso 2 (CA-18). |

## Pruebas
- **Tests del paso (`Tests (step)`):** `python3 -m unittest plugins/stepwise/scripts/tests/test_run_tests.py tests/test_path_lengths.py`: 93 total, 0 failed, 0 errors, 0 skipped, en 49.611s.
- **Migrations check:** `none`.
- **Lint/format:** `none`.
- **Type check:** `none`.
- **Alineación del plugin:** Plugin: no habilitado; Marketplace: no declarado.
- **Intentos:** 0.
- **Arreglos:** ninguno.
- **Fallos preexistentes que se dejaron:** ninguno.
- **Verificación manual:** 3 CA, 2 ok, 1 pendiente de confirmar por el usuario (CA-19), 0 después del merge (ver abajo).
- **Huella:** sha256:e1f668911f689f7152a1a2c1f8c553dc9a39dd80bd8e2d00762c766dbce3257e

### Tests del paso
- `plugins/stepwise/scripts/tests/test_run_tests.py`
- `tests/test_path_lengths.py`

### Verificación manual
- **CA-18:** la documentación describe el shell desde `git`, la unidad en mayúscula y los tres runners nuevos.
  - Pasos: 1. Leer `plugins/stepwise/README.md:45-48` y `:84`. 2. Leer el docstring de `plugins/stepwise/scripts/run_tests.py:16-37`. 3. Leer el caso 1 del Anexo B de `docs/migration-template.md:182-185`. 4. Leer `[Unreleased]` de `CHANGELOG.md`.
  - Esperado: `:45` describe el bash que sale de `git` y la unidad en mayúscula; `:47-48` nombran `flutter test`, Vitest y Playwright, y el modo genérico ya no nombra `flutter test`; el docstring dice lo mismo; el Anexo B dice desde qué versión salen llenos; `[Unreleased]` trae la viñeta `Added` de los runners.
  - Obtenido: `README.md:45` agrega el `bin\bash.exe` del Git del `PATH` ("so it also runs from PowerShell") y la unidad en mayúscula; `:47` lee, "since `2.2.0`", `flutter test`, Vitest y Playwright con sus reglas; `:48` dice "Jest, or another reporter of Vitest, Playwright or `flutter test`"; `:84` nombra los fixtures de los tres runners. El docstring de `run_tests.py` lista los cinco runners con sus reglas, el shell desde `git` y la unidad. `migration-template.md:184` agrega "**Desde `2.2.0`:**" con los tres runners y Windows. `CHANGELOG.md:7-8` trae `### Added` con la viñeta de los runners (que incluye Flutter, del paso 1). Ninguna de esas líneas cita un ADR. `:48` sigue nombrando `flutter test`, pero solo para sus otros reporters (igual que el origen): el usuario aceptó esa redacción en la revisión (R3).
  - Ejecutó: Claude
- **CA-19:** corrida real de `run_tests.py step` desde PowerShell en un proyecto Flutter y en uno con Vitest.
  - Pasos: 1. Abrir PowerShell, sin `CLAUDE_CODE_GIT_BASH_PATH` ni `SHELL` definidos, en la raíz de un proyecto Flutter cuyo `CLAUDE.md` tenga `- Tests (step): flutter test`. 2. Correr `python3 <ruta a esta copia de stepwise>\plugins\stepwise\scripts\run_tests.py step <un archivo de test>` (desde la rama `release-2.2.0-step-2`, o de `release-2.2.0` después del merge). 3. Repetir en la raíz de un proyecto con Vitest (`- Tests (step): npx vitest run`, o el comando del proyecto) con un archivo de test. 4. Pasar las dos salidas.
  - Esperado: las dos dan `Totals:` llenos (`<n> total, …`), no `not available`, y ninguna da `shell not found`.
  - Obtenido: pendiente de confirmar por el usuario. El usuario decidió en `/close` (2026-12-03) mergear el paso igual; queda en el checklist del PR principal y `/regression` no lo saca de draft hasta que se confirme.
  - Ejecutó: pendiente
- **CA-30:** el diff del paso no trae ninguno de los términos de la regla 1 (también rutas locales con `/`).
  - Pasos: 1. Desde la raíz, registrar los archivos nuevos con `git add -N .` y juntar `git diff release-2.2.0`. 2. Buscar sin distinguir mayúsculas, en las líneas agregadas, la lista de términos de la regla 1 (en la memoria privada de Claude), más el nombre del plugin de origen, las referencias a rondas o reglas del origen (`R<n> of`, `round <n>`, `rule <n>`, `ronda <n>`, `regla <n>`) y "ADR `", y revisar a mano las coincidencias de `regla <n>` que citan reglas de este ADR. 3. Comparar `run_tests.py` con el del origen en su versión final y los fixtures por hash.
  - Esperado: ningún término; un hallazgo es un `blocker`.
  - Obtenido: `grep` sin términos del origen; después de la revisión (R2), las únicas coincidencias son `regla 1` a `regla 4` de esta misma verificación, que citan reglas de este ADR. `run_tests.py` es igual al del origen salvo `_URL_SCHEME` (regla 3), `_FLUTTER_LOADING` (regla 2) y docstrings sin ADR ni reglas del origen. Los 11 fixtures `vitest_*.txt` y `playwright_*.txt` tienen el mismo hash de blob que las capturas (regla 4). Los docstrings de los tests nuevos citan CA-9 a CA-17 de este ADR.
  - Ejecutó: Claude

## Code review
`stepwise:code-reviewer` sobre el diff local del paso: **2 bloqueantes, 1 sugerencia y 0 preguntas.** El usuario eligió corregir el texto de CA-9 (R1) y dejar la línea del README anotada (R3).

| id | Tipo | Hallazgo | Resultado |
|---|---|---|---|
| R1 | blocker | CA-9 pedía el `Duration` de Vitest en segundos, pero el script (como el origen) lo deja tal cual (`985ms`). | Arreglado con la elección del usuario: CA-9 dice "tal como lo imprime Vitest (`ms` o `s`)"; el código no cambia. |
| R2 | blocker | El `Obtenido` de CA-30 citaba la numeración de reglas del ADR del origen. | Arreglado sin preguntar: se quitó la cláusula y la búsqueda suma `ronda <n>` y `regla <n>`. |
| R3 | suggestion | `README.md:48` sigue nombrando `flutter test` en el modo genérico, y CA-18 pide que no. | Anotado con la elección del usuario: la línea queda (solo nombra sus otros reporters) y el `Obtenido` de CA-18 lo registra. |

- **Pasada sobre los arreglos:** R1, R2 y R3 `fixed`, y la decisión de mergear con CA-19 pendiente bien registrada.
- **Deuda:** ninguna.
- **Huella:** sha256:e1f668911f689f7152a1a2c1f8c553dc9a39dd80bd8e2d00762c766dbce3257e

## Checklist del Paso
- [x] Código implementado según los CA del paso en el ADR.
- [x] Tests del paso creados, listados en "Tests del paso" y en verde (o fallos preexistentes registrados con la decisión del usuario). La suite completa la corre `/regression`.
- [x] Code review sin `blocker` abierto.
- [x] Verificaciones `después del merge` agregadas al checklist del PR principal (o ninguna). CA-19 queda pendiente del usuario y se agrega al checklist por su decisión de mergear igual.
- [x] Trazabilidad registrada en `docs/pull-requests/release-2.2.0/step-2.md`.
