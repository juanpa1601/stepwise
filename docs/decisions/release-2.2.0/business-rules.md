# Decisiones y Reglas de Negocio: release-2.2.0

- **Fecha:** 2026-12-03
- **Tipo:** feature
- **Rama Principal:** `release-2.2.0`
- **Fuente / Documento:** [prompt de `/spec`](../../prompts/release-2.2.0/2026-12-03-spec.md) y las respuestas de la entrevista (2026-12-03).

---

## 1. Contexto y Objetivo
`run_tests.py` solo reconoce pytest, unittest y Karma. Con `flutter test`, Vitest o Playwright cae en el modo genérico (`Totals: not available`), y `/regression` tiene que preguntar si la suite pasó. En Windows, además, una sesión en `c:\...` hace que Vitest no encuentre ninguna suite, y desde PowerShell (sin `CLAUDE_CODE_GIT_BASH_PATH` ni `SHELL`) el script da `shell not found` aunque Git Bash esté instalado.

`/stepwise:audit pr <num>` lee todo desde GitHub y prohíbe el checkout del PR (`plugins/stepwise/skills/audit/SKILL.md`, `plugins/stepwise/agents/code-reviewer.md`), así que no puede correr sus tests. Y una vez publicado el review, nadie vuelve sobre sus hallazgos.

El objetivo es publicar `2.2.0`: `run_tests.py` lee los tres runners y corre bien en Windows; `/audit pr` revisa sobre un checkout comprobado del PR y da seguimiento a un review ya publicado.

## 2. Criterios de Aceptación
**Paso 1: Windows y `flutter test`**
- **CA-1:** Dado Windows y el directorio de trabajo con la unidad en minúscula (`c:\...`), cuando corre `run_tests.py full` con un comando que imprime su directorio, entonces imprime `C:\...`; los fallos de un fixture de pytest siguen con rutas relativas a la raíz.
- **CA-2:** Dado Windows sin `CLAUDE_CODE_GIT_BASH_PATH` ni `SHELL` utilizables y el primer `git.exe` del `PATH` en `<Git>\cmd\` o `<Git>\mingw64\bin\`, con `<Git>\bin\bash.exe`, cuando se elige el shell, entonces es ese `bash.exe`.
- **CA-3:** Dado un `bash.exe` derivado que no existe o que cae en `System32`, `SysWOW64`, `Sysnative` o `WindowsApps`, un `git.exe` fuera de `cmd` o `mingw64\bin`, o ningún `git` en el `PATH`, cuando se elige el shell, entonces da `shell not found` (salida 2). `CLAUDE_CODE_GIT_BASH_PATH` y `SHELL` válidos ganan, en el orden de hoy; nunca se toma `bash` del `PATH`.
- **CA-4:** Dados `flutter_ok.txt` y `flutter_skip.txt` (salen con 0), cuando corre `full`, entonces sale con 0, `Totals:` da `<p+s> total, 0 failed, 0 errors, <s> skipped in <t>s` (`MM:SS` en segundos, también con más de 60 minutos) y `Failures: none`.
- **CA-5:** Dado `flutter_fail.txt` (sale con 1), cuando corre, entonces `Totals:` da `1 failed` y `Failures:` trae `- <ruta>::<nombre> — <ruta>:<línea>: <primera línea del error>`, con la ruta del frame del proyecto (no `package:` ni `dart:`), también con un solo archivo.
- **CA-6:** Dado `flutter_load.txt` (un archivo que no compila), cuando corre, entonces `Totals:` da `1 errors` y `Failures:` nombra el archivo con su propio error de compilación. Solo `loading <ruta absoluta>.dart [E]` es un archivo que no cargó: un test que falla y cuyo nombre empieza por `loading ` es un fallo.
- **CA-7:** Dadas líneas parecidas (el progreso `00:01 +3: <test>`, un resumen sin tiempo o con minuto de un dígito), cuando corre, entonces no se leen como `flutter test`.
- **CA-8:** Dado el paso 1 hecho, cuando corren sus tests, entonces pasan con `2.2.0` en `plugin.json` y en `tests/test_plugin_version.py:257` (`Tests (full)` lo corre `/regression`, CA-29).
- **CA-31 (manual: documentación):** Dado el paso 1 hecho, cuando se lee `CHANGELOG.md`, entonces `[Unreleased]` trae la viñeta `Fixed` del arreglo de Windows de `run_tests.py`.

**Paso 2: Vitest, Playwright y documentación de los runners**
- **CA-9:** Dado `vitest_ok.txt` (con `skip` y `todo`, sale con 0), cuando corre, entonces sale con 0 y `Totals:` da el total entre paréntesis de `Tests`, `skipped` = saltados + `todo` y el primer valor de `Duration` tal como lo imprime Vitest (`ms` o `s`).
- **CA-10:** Dados `vitest_fail.txt` y `vitest_frame.txt`, cuando corre, entonces `Totals:` da `1 failed` y `Failures:` trae `- <ruta> > <describe> > <test> — <ruta>:<línea>: <error>`, con la primera ubicación del proyecto fuera de `node_modules` (de `❯ <función> <ruta>:<l>:<c>` toma `<ruta>`).
- **CA-11:** Dados `vitest_nosuite.txt` (`Tests  no tests`) y `vitest_unhandled.txt` (`Errors  1 error`), cuando corre, entonces cada archivo sin suite y cada error no manejado suma a `errors`; un encabezado `|<proyecto>| ` y las líneas `Type Errors`/`Errors` no rompen el resumen.
- **CA-12:** Dadas líneas parecidas (`Tests` sin total, `Test Files` sola, `Tests` sin `Test Files` antes) y la salida de Jest de los tests actuales, cuando corre, entonces no se leen como Vitest.
- **CA-13:** Dado `playwright_ok.txt` (reporter `list`, sale con 0), cuando corre, entonces `Totals:` da la suma de los conteos, los saltados y el tiempo de `passed (<t>)` (`ms`, `s`, `m`, `h`) en segundos.
- **CA-14:** Dados `playwright_fail.txt` y `playwright_testdir.txt`, cuando corre, entonces `Totals:` da `1 failed` y `Failures:` trae el título del test y `<spec>:<línea>` de su frame en el proyecto.
- **CA-15:** Dado `playwright_flaky.txt` (sale con 0), cuando corre, entonces el flaky cuenta como pasado y `Note:` dice `1 flaky (passed on retry)`, unido con `; ` a otra nota si la hay.
- **CA-16:** Dados `playwright_stop.txt` y `playwright_teardown.txt`, cuando corre, entonces `did not run` es saltado, `interrupted` es fallido, `<n> error was not a part of any test` suma a `errors`, el bloque solo cuenta después de `Running <n> tests using <w> workers`, y sin `passed (<t>)` el tiempo es el medido por el script (un solo comando) o `n/a` (cadena).
- **CA-17:** Dado `Tests (full)` = `<vitest> && <playwright>`, cuando corre, entonces `Totals:` trae una fila por comando; con Vitest rojo, la de Playwright dice `not run`.
- **CA-18 (manual: documentación):** Dado el paso 2 hecho, cuando se leen, entonces `plugins/stepwise/README.md:45` describe el bash que sale de `git` y la unidad en mayúscula, `:47-48` nombran los tres runners y el modo genérico ya no nombra `flutter test`; el docstring de `run_tests.py` dice lo mismo; el caso 1 del Anexo B (`docs/migration-template.md:182`) dice desde qué versión salen llenos; y `[Unreleased]` trae la viñeta `Added` de los runners.
- **CA-19 (manual: corrida real, solo la corre el usuario):** Dado el paso 2 hecho, cuando el usuario corre `run_tests.py step <archivo>` desde PowerShell en la raíz de un proyecto Flutter y de uno con Vitest suyos, entonces los dos dan `Totals:` llenos y ninguno da `shell not found`.

**Paso 3: `/audit pr` sobre el checkout del PR**
- **CA-20 (manual: texto de skill):** Dada `skills/audit/SKILL.md`, cuando se lee `pr <num>`, entonces lee `## Project commands` antes de cualquier checkout (`pr` también exige `Tests (step)` y `Traceability`), toma las rutas con `pulls/<num>/files --paginate` (con el nombre anterior de un renombrado) y solo hace checkout con el PR abierto, del mismo repo, sin tocar `.claude/` en ningún nivel, `.mcp.json`, ningún `CLAUDE.md` ni `CLAUDE.local.md`, con la lista completa (`changedFiles`), sin rutas ignoradas localmente y sin cambios en archivos con seguimiento.
- **CA-21 (manual: texto de skill):** Dada la misma skill, cuando hace el checkout, entonces `git fetch origin <headRefName>`, y solo si `origin/<headRefName>` es `headRefOid`, `git -c core.hooksPath=<ruta sin hooks> switch --detach <headRefOid>`; lee local solo si `HEAD` es `headRefOid`; con el árbol sucio se detiene; ante cualquier otra falla vuelve y lee desde GitHub, diciendo por qué; vuelve a la rama original antes del borrador; nunca `stash`, `reset`, `--force`, commit ni push.
- **CA-22 (manual: texto de skill):** Dado el checkout comprobado, cuando termina el review, entonces lista los archivos de test que el PR cambia y solo con el sí del usuario los corre con `stepwise:test-runner step` (bloque `test-runner-foreground`), no si el `Tests (step)` del checkout difiere del de la sesión; cada fallo es un `blocker`.
- **CA-23 (manual: texto de agente):** Dado `agents/code-reviewer.md`, cuando recibe scope `PR` con `checkout: <sha>`, entonces lee el checkout local con Read, Grep y Glob; sin esa línea, solo desde GitHub, como hoy; nunca hace `fetch` ni `checkout`.

**Paso 4: seguimiento de reviews y publicación**
- **CA-24 (manual: texto de skill):** Dado un review nuevo de `pr <num>`, cuando se arma, entonces cada comentario inline empieza con `R<n> · <tipo>`, el resumen lista todos los hallazgos y termina con `<!-- stepwise:audit-pr -->`.
- **CA-25 (manual: texto de skill):** Dado un PR con un review con ese marcador (o, sin él, uno que el usuario elige y enumera hallazgos con `path:line`), cuando corre `pr <num>`, entonces solo hace seguimiento, sin `code-reviewer` ni tests: ubica cada hallazgo por contenido (`baseRefName` si está mergeado, `headRefOid` si está abierto), los commits posteriores por ancestría (`compare`), y lo marca `resuelto en #<n> (<fecha>)`, `resuelto en <sha>`, `abierto` o `no se puede determinar`; a un `blocker` de tests fallando de un PR mergeado le agrega el tiempo en rojo, con `no verificado con CI`.
- **CA-26 (manual: texto de skill):** Dado el seguimiento listo, cuando se publica con aprobación, entonces edita el review propio con `gh api -X PUT … --input <archivo>` (la sección entre `<!-- stepwise:audit-followup -->` y `<!-- /stepwise:audit-followup -->`) o, si es de otra persona, comenta en el PR con su link.
- **CA-27 (manual: documentación):** Dados `plugins/stepwise/README.md` (`:12`, `:23`, versión en `:87`), `README.md:18` y `CHANGELOG.md`, cuando se leen, entonces describen el checkout, la entrada `checkout: <sha>` y el seguimiento, y `[Unreleased]` trae las viñetas `Added` de `/audit pr`.
- **CA-28 (manual: sesión real, solo la corre el usuario):** Dado un PR abierto de un repo desechable en GitHub con un test cambiado, cuando el usuario corre `/stepwise:audit pr <num>`, entonces hace el checkout separado, pregunta antes de correr el test, vuelve a la rama original y publica (con aprobación) un review con ids y marcador; un segundo `/stepwise:audit pr <num>` después de un commit que corrige un hallazgo hace solo el seguimiento y lo marca `resuelto en <sha>`.

**Todos los pasos**
- **CA-29:** Dado cada paso hecho, cuando corre `Tests (full)`, entonces pasa, con `test_shared_blocks.py`, `test_full_suite_owner.py` y `test_path_lengths.py` sobre los archivos nuevos.
- **CA-30 (manual: revisión del diff):** Dado el diff de cada paso, cuando se busca con la lista de términos de la regla 1 (también rutas locales con `/`), entonces no aparece ninguno; un hallazgo es un `blocker`.

## 3. Reglas de Negocio Clave
1. **Saneamiento** (usuario, no negociable): igual que en `release-2.1.0`. Nada nombra el repo de origen, su organización, sus proyectos, sus PR, commits, ADR ni CA, rutas locales ni personas, tampoco en docstrings, tests ni fixtures. Los docstrings de los tests citan los CA de este ADR. Las fuentes y los términos están en la memoria privada de Claude, fuera del repo.
2. **Mismo comportamiento que el origen,** con los nombres de stepwise (`stepwise:code-reviewer`, `stepwise:test-runner`) y los marcadores `<!-- stepwise:audit-pr -->` y `<!-- stepwise:audit-followup -->`. Los textos que escriben las skills (`resuelto en`, `abierto`, `no se puede determinar`, `no verificado con CI`, `seguimiento no publicado`) quedan literales en español. Un cambio elegido en la revisión del paso 1 (usuario): en `flutter test`, solo `loading <ruta absoluta>.dart [E]` cuenta como archivo que no cargó (CA-6). Tres cambios elegidos en la revisión del paso 3 (usuario), en `/audit pr`: las rutas del PR salen una línea por archivo y el corte se mide contra `changedFiles` sin contar los nombres anteriores; la comprobación de rutas ignoradas también cubre los archivos que el `switch` cambia entre `HEAD` y `headRefOid`; y el ADR del PR se copia fuera del repo también con checkout (CA-20, CA-21). En la revisión del paso 4 (usuario): el seguimiento de un PR mergeado cuenta primero los commits del PR posteriores al review, antes del merge (`resuelto en <sha>`, sin tiempo en rojo), y la sección usa `#<p>` para el PR que resolvió un hallazgo, `mergedAt` y un `R<k>` definido (CA-25).
3. **Se conserva lo propio de stepwise en `run_tests.py`:** los frames con esquema URL (`http:`, `webpack:`) no son ubicaciones del proyecto, y sus tests siguen. El cambio se integra a mano, no se reemplaza el archivo.
4. **Fixtures:** capturas reales de Flutter 3.44.0, Vitest 5.1.1 y Playwright 1.65.1 en Windows, con la raíz como `{ROOT}`; se traen sin cambios. El docstring de `test_run_tests.py` nombra las versiones, no el proyecto donde se capturaron.
5. **Reconocimiento:** cada runner se reconoce solo por su línea o bloque de resumen, con `fullmatch` después de quitar ANSI, como Karma; sin él, modo genérico. Cada comando de una cadena aporta un solo resumen.
6. **Windows:** la unidad en minúscula de `Path.cwd()` pasa a mayúscula en la raíz y el `cwd` del comando, y nada más cambia. El bash desde `git` va después de `CLAUDE_CODE_GIT_BASH_PATH` y `SHELL`, recorre las carpetas del `PATH` (no `shutil.which`, que también mira el directorio actual) y pasa las mismas exclusiones de hoy.
7. **Checkout solo si se comprueba** (CA-20, CA-21): HEAD separado, sin hooks de git, sin tocar el trabajo del usuario; los tests del PR solo con un sí a la lista exacta, los corre `test-runner`, nunca `code-reviewer`.
8. **Seguimiento:** solo lee; lo que no se ubica es `no se puede determinar`, nunca `resuelto`; el tiempo en rojo es una inferencia marcada como tal; nada se publica sin aprobar el texto exacto (el hook `ask_gh_api_writes` ya pide confirmación para `PUT` y `POST`).
9. **Versión `2.2.0`, menor:** agrega comportamiento sin romper el existente. Se sube una vez, en el paso 1, porque `tests/test_plugin_version.py` lo exige apenas cambia `plugins/stepwise/`.
10. **CHANGELOG:** en inglés y con el formato de `[2.1.0]`; cada paso agrega sus viñetas en `[Unreleased]`, que se renombra al publicar. `docs/migration-template.md` sigue en español.

## 4. Fuera de Alcance
- Jest, otros runners y otros reporters (`flutter test -r`, Vitest distinto de `default`, `dot` o `github` de Playwright).
- Volver a capturar las salidas de los runners.
- PowerShell como shell del comando, y cambios en macOS o Linux.
- Checkout de PRs de fork, o un worktree para auditar.
- Editar los comentarios inline de un review publicado, o verificar el tiempo en rojo con CI.
- Los modos `self` y `comments` de `/audit`.
- El tag `stepwise--v2.2.0` y la release de GitHub: se crean después del merge del PR principal.

## 5. Solución y Trade-offs
- **Opción seleccionada:** traer el cambio del origen, saneado y con los nombres de stepwise, en 4 pasos (usuario): Windows con Flutter, Vitest y Playwright con su documentación, el checkout de `/audit pr`, y el seguimiento con la publicación.
- **Alternativa descartada:** copiar los archivos de una vez, sin ADR ni pasos; perdería el arreglo propio de `run_tests.py` y la revisión de saneamiento por paso.
- **Trade-off aceptado:** tres parsers más van contra "el plugin no depende del stack"; se acepta porque están medidos con salidas reales. `/audit pr` con el árbol sucio no revisa hasta que el usuario lo limpie.

## 6. Riesgos
- **Integración de `run_tests.py`:** el diff del origen no aplica sobre el archivo de stepwise; CA-29 y los tests de frames con URL lo cubren.
- **Un formato nuevo de un runner** cae en el modo genérico, que sigue funcionando.
- **La sesión queda en el head del PR** si `/audit pr` se corta; el resumen inicial dice cuál era la rama original.
- **Ejecutar tests de otra persona:** solo con el sí a la lista exacta (CA-22).
- **Fuga al repo público:** tests y docstrings del origen citan proyectos, CA y reviews privados; CA-30 en cada paso.
- **Sesiones reales pendientes:** CA-19 y CA-28 solo los corre el usuario; si no se corren antes de `/regression`, quedan anotados en el PR principal.

## 7. Pasos de Implementación
1. **Paso 1: Windows y `flutter test`** (CA-1 a CA-8, CA-29 a CA-31): `run_tests.py` (`main`, `execute`, `choose_shell`, regex y fallos de Flutter), `test_run_tests.py`, `fixtures/flutter_*.txt`, `plugin.json` en `2.2.0`, `tests/test_plugin_version.py:257` y `CHANGELOG.md`.
2. **Paso 2: Vitest, Playwright y documentación de los runners** (CA-9 a CA-19, CA-29, CA-30): `run_tests.py` (regex, `summaries()`, fallos, nota de flaky, docstring), `test_run_tests.py`, `fixtures/vitest_*.txt` y `playwright_*.txt`, `plugins/stepwise/README.md:45-48`, `docs/migration-template.md:182` y `CHANGELOG.md`.
3. **Paso 3: `/audit pr` sobre el checkout del PR** (CA-20 a CA-23, CA-29, CA-30): `skills/audit/SKILL.md` (§0.1 y §3) y `agents/code-reviewer.md`.
4. **Paso 4: seguimiento de reviews y publicación** (CA-24 a CA-30): `skills/audit/SKILL.md` (descripción, ids, marcador, sección de seguimiento), `plugins/stepwise/README.md`, `README.md:18`, `CHANGELOG.md` y la sesión de CA-28.

## 8. Decisiones Abiertas
Ninguna.
