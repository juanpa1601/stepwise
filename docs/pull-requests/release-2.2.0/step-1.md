# [release-2.2.0] Paso 1: Windows y flutter test

- **Rama:** `release-2.2.0-step-1`
- **Rama Destino (Sub-PR):** `release-2.2.0`
- **PR Principal:** `release-2.2.0` $\rightarrow$ `main`
- **Documento de Decisiones:** `docs/decisions/release-2.2.0/business-rules.md`

---

## 1. Resumen del Paso
`scripts/run_tests.py` corre en Windows con la letra de unidad en mayúscula y, sin `CLAUDE_CODE_GIT_BASH_PATH` ni `SHELL`, toma el `bin\bash.exe` del Git cuyo `git.exe` va primero en el `PATH`. Además lee los resúmenes de `flutter test`: `Totals:` y `Failures:` salen llenos, y un archivo que no compila cuenta como error. Es el cambio del origen con los nombres de stepwise, conservando el arreglo propio de los frames con esquema URL (regla 3) y con un cambio elegido en la revisión (R2, regla 2). Sube la versión a `2.2.0`. Cubre CA-1 a CA-8, CA-29 (lo corre `/regression`), CA-30 y CA-31.

## 2. Qué se hizo (Detalle de Cambios)
- `plugins/stepwise/scripts/run_tests.py`: `git_bash`, el tercer candidato de `choose_shell`, `upper_drive` para la raíz y el `cwd` de `execute`; las regex de Flutter, `flutter_failures` y su rama en `summaries()`; el docstring del módulo.
- `plugins/stepwise/scripts/tests/test_run_tests.py`: `variant` pasa a `ProjectCase` y `run_script` acepta `cwd`; `FlutterTests` (11 tests, CA-4 a CA-7); 7 tests nuevos en `ShellTests` y 3 en `WindowsShellTests` (CA-1 a CA-3); el docstring nombra las versiones de Flutter de las capturas.
- `plugins/stepwise/scripts/tests/fixtures/flutter_ok.txt`, `flutter_skip.txt`, `flutter_fail.txt`, `flutter_load.txt` (nuevos): capturas reales, idénticas a las del origen.
- `plugins/stepwise/.claude-plugin/plugin.json` y `tests/test_plugin_version.py`: versión `2.2.0`.
- `CHANGELOG.md`: `### Fixed` en `[Unreleased]` con el arreglo de Windows.
- `docs/decisions/release-2.2.0/business-rules.md`: CA-6 y la regla 2 con el cambio de R2; CA-8 sin la viñeta del CHANGELOG, que pasa al nuevo CA-31 manual (R1); el paso 1 cubre CA-29 a CA-31.

## 3. Decisiones Específicas del Paso
| Decisión | Justificación / Por qué |
|---|---|
| `run_tests.py` se integró a mano sobre el de stepwise, no se reemplazó. | Regla 3: el diff del origen no aplica por el arreglo propio de los frames con esquema URL, que se conserva. |
| Los docstrings de los tests nuevos citan `release-2.2.0` CA-1 a CA-7, sin rondas de revisión ni reglas del origen. | Regla 1. |
| La viñeta `Added` de Flutter no va en este paso. | El ADR la deja para el paso 2 (CA-18), junto con Vitest y Playwright. |
| Los archivos nuevos se registraron con `git add -N`. | `tests/test_path_lengths.py` solo ve los archivos de `git ls-files`. |

## Pruebas
- **Tests del paso (`Tests (step)`):** `python3 -m unittest plugins/stepwise/scripts/tests/test_run_tests.py tests/test_plugin_version.py tests/test_path_lengths.py`: 84 total, 0 failed, 0 errors, 0 skipped, en 30.160s.
- **Migrations check:** `none`.
- **Lint/format:** `none`.
- **Type check:** `none`.
- **Alineación del plugin:** Plugin: no habilitado; Marketplace: no declarado.
- **Intentos:** 0.
- **Arreglos:** ninguno.
- **Fallos preexistentes que se dejaron:** ninguno.
- **Verificación manual:** 2 CA, 2 ok, 0 pendientes de confirmar por el usuario, 0 después del merge (ver abajo).
- **Corrida en `/close`:** la huella cambió (arreglos de la revisión R1 y R2).
- **Huella:** sha256:5de7d7b8f0bd4373a863972170c4d4be31a8459659243e7d7f74583b923136e1

### Tests del paso
- `plugins/stepwise/scripts/tests/test_run_tests.py`
- `tests/test_plugin_version.py`
- `tests/test_path_lengths.py`

### Verificación manual
- **CA-31:** `[Unreleased]` de `CHANGELOG.md` trae la viñeta `Fixed` del arreglo de Windows de `run_tests.py`.
  - Pasos: 1. Abrir `CHANGELOG.md`. 2. Leer la sección `## [Unreleased]`.
  - Esperado: un `### Fixed` con la viñeta de `scripts/run_tests.py` en Windows (unidad en mayúscula y `bin\bash.exe` del Git del `PATH`), en inglés y con el formato de `[2.1.0]`.
  - Obtenido: `CHANGELOG.md:7-8` tiene `### Fixed` y la viñeta **`scripts/run_tests.py` on Windows**, que describe la unidad en mayúscula y el `bash.exe` del Git del `PATH`, y que nunca busca `bash` en el `PATH`.
  - Ejecutó: Claude
- **CA-30:** el diff del paso no trae ninguno de los términos de la regla 1 (también rutas locales con `/`).
  - Pasos: 1. Desde la raíz, registrar los archivos nuevos con `git add -N .` y juntar `git diff release-2.2.0`. 2. Buscar sin distinguir mayúsculas, en las líneas agregadas, la lista de términos de la regla 1 (en la memoria privada de Claude), más el nombre del plugin de origen y las referencias a rondas o reglas del origen (`R<n> of`, `round <n>`, `rule <n>`). 3. Comparar `run_tests.py` con el del origen en el mismo punto: el código es igual salvo el arreglo propio de stepwise (regla 3), y el resto de las diferencias son docstrings.
  - Esperado: ningún término; un hallazgo es un `blocker`.
  - Obtenido: `grep` sin coincidencias (exit 1), también después de los arreglos de la revisión. La comparación de `run_tests.py` con el origen solo muestra `_URL_SCHEME` y su uso en `karma_failures` (regla 3), `_FLUTTER_LOADING` (cambio de la regla 2, R2 de la revisión) y docstrings sin el ADR ni las reglas del origen. Los cuatro `flutter_*.txt` tienen el mismo hash de blob que las capturas (regla 4). Los docstrings de los tests nuevos citan CA-1 a CA-7 de este ADR.
  - Ejecutó: Claude

## Code review
`stepwise:code-reviewer` sobre el diff local del paso: **1 bloqueante, 1 sugerencia y 1 pregunta.** El usuario eligió marcar manual la viñeta del CHANGELOG (R1), arreglar la sugerencia (R2) y dejar `Tests (full)` a `/regression` (R3).

| id | Tipo | Hallazgo | Resultado |
|---|---|---|---|
| R1 | blocker | CA-8 exigía la viñeta `Fixed` del CHANGELOG, sin marca manual y sin test. | Arreglado: CA-8 queda en la versión y los tests del paso; la viñeta pasa al nuevo CA-31 `(manual: documentación)`, con su verificación manual. En la segunda pasada faltaba el conteo de `Verificación manual` en `## Pruebas` (1 → 2 CA); el usuario eligió corregirlo sin otra pasada. |
| R2 | suggestion | Con un solo archivo, un test de Flutter cuyo nombre empieza por `loading ` se contaba como archivo que no cargó. | Arreglado: `_FLUTTER_LOADING` exige una ruta `.dart` absoluta, con el test `test_test_named_loading_is_a_failure`; CA-6 y la regla 2 del ADR anotan el cambio respecto del origen. |
| R3 | question | ¿`Tests (full)` de CA-8 y CA-29 se corre en este paso? | No: la corre `/regression`; CA-8 lo dice. |

- **Pasada sobre los arreglos:** R2 y R3 `fixed`; R1 correcto salvo el conteo, corregido con el sí del usuario. Los totales de `## Pruebas` los reescribe la corrida de `/close`.
- **Deuda:** ninguna.
- **Huella:** sha256:5de7d7b8f0bd4373a863972170c4d4be31a8459659243e7d7f74583b923136e1

## Checklist del Paso
- [x] Código implementado según los CA del paso en el ADR.
- [x] Tests del paso creados, listados en "Tests del paso" y en verde (o fallos preexistentes registrados con la decisión del usuario). La suite completa la corre `/regression`.
- [x] Code review sin `blocker` abierto.
- [x] Verificaciones `después del merge` agregadas al checklist del PR principal (o ninguna).
- [x] Trazabilidad registrada en `docs/pull-requests/release-2.2.0/step-1.md`.
