# PythonCppPlugin

One application container registers three independent LeTTo plugin types:
`Python`, `Cpp`, and `SQL`. All use the same Jobe container. The Docker container and
service registration name is `PythonCppPlugin`; image repositories use lowercase
`klausstocker/python-cpp-plugin` and `klausstocker/python-cpp-plugin-jobe`.

The Programming and Circuit images use Python 3.14.11 on Debian Trixie slim.
Jobe uses Ubuntu 26.04's Python 3.14. Rebuild the plugin images with fresh base
images to receive current Debian OpenSSL and zlib security updates.
See [dependencies and upgrades](DEPENDENCIES.md) for versions, runtime details,
and the update procedure.

## Repository layout and local verification

- `core/` contains the LeTTo protocol DTOs, service lifecycle, Open API,
  teacher dialog state, and shared client scripts.
- `plugins/programming/` contains the Python, C/C++, and SQL plugins, their
  execution and grading code, resources, and application entry point.
- `jobe/` contains the execution service. The Compose file and proxy routes
  continue to use the two existing images and the three existing URL prefixes.

For grading, LeTTo sends the answer and the complete question configuration
together to `/open/score`. The plugin evaluates each request independently.
The temporary configuration ID is used by the teacher dialog.

Run builds from the repository root with `bash build.sh --no-push` on Linux
or `build.bat --no-push` on Windows. The Programming Dockerfile is
`plugins/programming/Dockerfile` and both images use the repository root as the
build context. Builds and tests are run locally. To check three reference answers
against a running local Compose stack, run
`python scripts/check_compose_scores.py http://127.0.0.1:8209`.
To run the application directly from the
checkout with the optional local dialogs:

```bash
RESOURCE_DIR="$PWD/plugins/programming/resources" PLUGIN_DEV_UI=true \
  PLUGIN_REGISTER_ON_READY=false python -m uvicorn plugins.programming.main:app
```

The `/dev` routes serve local teacher and student dialogs. For execution and
grading integration checks, start a test Jobe instance via the existing Compose
file. Keep test builds local with `--no-push` and use test volumes and a test
LeTTo setup for deployment checks.

## Installing the shared Python package

The service helpers are distributed as `letto-pluginpython-shared` 0.1.0
(Python 3.14+). Existing imports such as `from shared.check import checkCode`
remain compatible. Install the package explicitly when migrating an existing
development environment:

```powershell
.venv/Scripts/python.exe -m pip install -r requirements.txt -e .
```

On Linux use `.venv/bin/python`. For a regular installation use `python -m pip
install .`. The package declares its own helper dependencies; `requirements.txt`
also supplies the FastAPI service dependencies. The wheel includes Python, C/C++
and SQL examples and runner support files, so these helpers work outside the
checkout. Editable installs read the examples and C/C++ support files from the
checkout. `app.dataset_helper` remains a compatibility import for the dataset
helpers now provided by `shared.dataset_helper`.

The Docker build installs the package into site-packages; it no longer depends
on `/app/shared`. Rebuild the plugin image to migrate; Jobe needs no changes.
Package builds use [Hatchling](https://hatch.pypa.io/latest/config/build/) 1.33.0
as the build backend, including its asset mapping support.
For distribution and installed-package regression checks:

```powershell
.venv/Scripts/python.exe -m pip install build
.venv/Scripts/python.exe -m build
.venv/Scripts/python.exe -m pip install --force-reinstall --no-deps dist/letto_pluginpython_shared-0.1.0-py3-none-any.whl
.venv/Scripts/python.exe scripts/test_installed_package.py
```

The build checks the source distribution by building the wheel from it. The
test runner stages the application and tests outside the checkout without
`plugins/programming/shared/`, verifies the installed package location, and exercises endpoints and
bundled assets. Optional arguments select additional unittest modules, including
Jobe integration tests when a Jobe server is available.
After testing a wheel, reinstall with `pip install -e .` to resume editable work.

The Python execution URLs remain under `/pluginpython`. The C/C++ plugin uses
`/plugincpp/run`, `/plugincpp/check`, `/plugincpp/scorePlugin` and
`/plugincpp/example`, with its own `CppScript.js` and `CppConfigScript.js`.
The shared `/open/pluginlist` and `/open/generalinfolist` advertise all three types.
Execution endpoints use the same token authentication and uploaded-file storage.

SQL exercises use `/pluginsql/run`, `/pluginsql/check`, and `/pluginsql/scorePlugin`.
Teachers prepare a fresh in-memory SQLite database using SQL; student
SQL then executes before Python unit tests inspect `answer.results`, `answer.rows`,
and `answer.connection`. Scores are the fraction of passing tests. SQL has a
smaller configuration dialog without linting or formatting settings. It reuses
Jobe's standard-library `sqlite3`; no additional Jobe packages are required.
The Format button follows the active teacher tab: sqlparse 0.6.0 for preparation
and starter SQL, Ruff 0.17.0 for Python tests. Students get Format Code for SQL.
sqlparse is installed in the plugin service, with fixed defaults and no effect on
grading. Rebuild the plugin image or reinstall requirements after this addition.
See [SQL help](plugins/programming/resources/help/SQL.html) and the [example](examples/SQL/README.md).
With the development UI enabled, open `/pluginsql/dev/config`.
SQL's Configuration tab contains CPU time, the student Run option, and a table of
question dataset variables. Python unit tests access them through the generated
`dataset.py`: `from dataset import DATASET_VARIABLES`, then
`DATASET_VARIABLES['name'].value` / `.unit` (or `from dataset import n`). Current
LeTTo dataset values are passed to grading, and applying examples preserves them.
The UnitTest tab offers five examples (SELECT, INSERT, UPDATE, DELETE, JOIN)
with an Apply button and confirmation before replacing code. Check and score
output includes elapsed request time. Jobe Python's SQLite library was verified
as 3.46.1 on 2026-10-16; see the SQL and environment help for the dated snapshot.
Deploy the updated `proxy/pluginpythoncpp.conf` and reload the proxy to expose
the SQL routes, then refresh the service registration to advertise the new type.

The student and teacher Format buttons call `/pluginpython/format` (Ruff) and
`/plugincpp/format` (clang-format). Formatter configuration is saved with each
question. C/C++ questions also support additional compiler flags for run,
compile, tests, and grading. See [formatting configuration](plugins/programming/resources/formatting/README.md).

Open `http://localhost:8209/plugincpp/dev/config` for the C/C++ development dialog.
Select C17 or C++17 for answers; teacher tests use Catch2 and default to C++17.
Jobe includes [{fmt}](https://fmt.dev/latest/api/): use `#include <fmt/format.h>`
and `fmt::format("Hello {}", "world")` in C++ answers or teacher tests.
Run and Catch2 grading link fmt automatically with `-lfmt`; Compile
checks the headers without linking. No additional compiler flags are needed.
Rebuild and recreate both the plugin and Jobe services to enable this support.
Ubuntu `libfmt-dev` 10.1.1+ds1-4build1 was verified in the rebuilt Jobe image
on 2026-10-31; see [dependency versions](DEPENDENCIES.md).
The three C/C++ examples cover functions, stdout and file access. Their starter
code intentionally needs completing. Each Catch2 TEST_CASE contributes one
equally weighted case to the grade. Student Run Code needs a main function;
function answers evaluated through Catch2 can omit main.

Switching the answer language shows a reminder to check the template and test
forward declarations. C answers need C linkage (`extern "C"`); C++ answers use
C++ linkage. The bundled tests use `__has_include("answer.c")` to define
`ANSWER_LINKAGE` automatically, so the same tests work after switching languages.
The C/C++ help includes this pattern for custom tests. The tests themselves are
always C++, so `__cplusplus` cannot distinguish the answer language.

C/C++ overview help is in `plugins/programming/resources/plugins/Cpp/Cpp.html`; detailed help is in
`plugins/programming/resources/help/Cpp.html` and served at `/plugincpp/help`. Its static resources
are served at `/plugincpp/static/`. Python help remains separate.

For the first deployment after the Docker rename, stop the previous Compose
project before starting the new one, because both use ports 8209 and 4000:

On the Linux playground, run the cleanup script before installing the new files:

```bash
sudo bash migrate-old-plugin.sh --dry-run
sudo bash migrate-old-plugin.sh
```

It stops only `letto-pluginpython` and `letto-jobe`, and removes the legacy
`/opt/letto/docker/compose/letto/docker-service-pluginpython.yml` and
`/opt/letto/docker/proxy/pluginpython.conf`. Already-installed replacement files
are kept. Optional positional arguments select another Compose directory and
proxy directory. Install the new files afterwards, start the new deployment,
then validate and reload the proxy. Container data and volumes are retained.

For local Windows development, use:

```powershell
docker compose -p letto-plugin-python --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml down --remove-orphans
.\build.bat --no-push
.\start_development.bat
```

This stops the previous containers without deleting their persistent volumes.
Compose now uses project `python-cpp-plugin`, service `pythoncppplugin`, and
containers `PythonCppPlugin` and `PythonCppPlugin-jobe`. Jobe retains its network
alias `jobe`. Uploads stay in `pluginpython/files` under `VOLUME_IMAGES`.
Compose sets the upload directory permissions automatically before starting the plugin.
The proxy configuration includes all three URL prefixes. Compose uses locally built `latest`
images by default; set `PLUGIN_IMAGE_TAG` to deploy another published tag.

## Standalone development dialog

On Windows, run `build.bat --no-push` to build both images locally, then
`start_development.bat` to start them with `.env.docker-local`. The start script
enables the development UI and disables Letto registration automatically,
creates `nw-letto` if needed, and uses local images without pulling.

For local GUI tests without Letto, set `PLUGIN_DEV_UI=true` and
`PLUGIN_REGISTER_ON_READY=false` in `.env.docker-local`, then recreate the
plugin container using the local Docker commands below. The image must contain
this development router; rebuild it when testing source changes.

Open `http://localhost:8209/pluginpython/dev/config`. The dialog uses the normal
plugin execution endpoints and the Jobe container. Bundled resources are served
at `/pluginpython/dev/resources/`, for example
`/pluginpython/dev/resources/plugins/Python/PythonConfigScript.js`.
The SQL dialog is at `http://localhost:8209/pluginsql/dev/config`.
Student editor previews with Example 1 are available at:

- Python: `http://localhost:8209/pluginpython/dev/student`
- C/C++: `http://localhost:8209/plugincpp/dev/student` (the first C example)
- SQL: `http://localhost:8209/pluginsql/dev/student`

These pages load the normal editable student editor, including formatting,
execution and the restart button with its Yes/No confirmation. They use the
same execution endpoints as LeTTo; Python/C/C++ execution requires Jobe.
Edits stay in the current page; reloading restores the example's starter code.

Inside LeTTo, SQL uses `configPluginSQL` and does not require `PLUGIN_DEV_UI`.
Its config script loads editor support if the student script has not been loaded.
For a blank SQL dialog, verify the deployed image contains both SQL scripts and
that the installed proxy configuration forwards `/pluginsql/`. After deploying
updated scripts, refresh LeTTo's plugin registration and reload the browser page.

The HTML and rendered-result previews for Python, C/C++ and SQL reuse the
student editor in read-only mode. They show `indication` from the plugin DTO
(falling back to the question configuration), without publishing teacher tests
or preparation SQL. The editor runs in an isolated frame; its scripts and Ace
are served by the regular public static routes, without `PLUGIN_DEV_UI`.
Each plugin serves its bundled preview PNG through FastAPI at
`<serviceBase>/static/editor-preview.png`. The LeTTo `/open/imageurl` endpoint
and load/reload DTOs return its public URL, with a content-derived version in
the query string. The `/open/image` endpoint also supports the Base64-image
protocol and includes the same static URL. `LETTO_PLUGIN_URI_EXTERN` (or
`letto_plugin_uri_extern`) supplies the public service address behind the proxy.
The Programming previews show short, syntax-highlighted examples. Regenerate these images
with `python scripts/render_editor_previews.py` using the existing Pillow
installation; no browser, execution service, or question data is needed.

Ace is bundled and served by the plugin server, including Python/C++ modes,
the Monokai and Chrome themes and the search dialog. Editors follow LeTTo's
design through the bundled `plugintools.js` helpers: dark and soft-dark use Monokai with green
output on black; default, soft-light and high-contrast use Chrome with black
output on white. Design changes update open editors and output colors.
Light is the default when LeTTo is absent or the theme helper scripts fail.
The service embeds `plugins/plugintools.js` before `plugins/editor-theme.js`
and the language scripts in `javascriptLibrariesLocal`; standalone previews
load the same files in that order. Refresh LeTTo's plugin registration after
deploying these resources.
Configuration dialogs share `plugins/config-theme.js`, loaded before the language
scripts. Its scoped stylesheet uses LeTTo's Ionic color and font variables for
panels, tabs, inputs and buttons, with light/dark fallbacks for standalone use.
Code editors and output retain their existing fonts and themes.
Student browsers need access only to
your server for the editor. The standalone development dialog still loads
jQuery from its CDN; LeTTo supplies its own jQuery.

`PLUGIN_DEV_UI` defaults to `false`. Leave it unset or false in production:
the dialogs, student previews and complete development resource mount then return 404.
Changing the flag requires restarting the plugin process.

## Plugin help

Both detailed help pages link to the shared
[execution environment and tools](plugins/programming/resources/help/Environment.html) page, served
at `/pluginpython/static/help/Environment.html` and
`/plugincpp/static/help/Environment.html` (also `/static/help/Environment.html`).
It documents verified Jobe Python/library and GCC/G++ versions, Catch2, Pylint,
Ruff and clang-format, with links to their official documentation. Update its
dated version snapshot after dependency upgrades; see [dependencies](DEPENDENCIES.md).

`plugins/programming/resources/plugins/Python/Python.html` contains the short overview shown by Letto.
Detailed help lives in `plugins/programming/resources/help/Python.html`, is included in the plugin
image, and is served at `/help` (also `/pluginpython/help` through the proxy).
The configuration dialog receives this detailed help separately from the overview.
Public plugin resources are served through FastAPI StaticFiles at `/pluginpython/static/`
(also `/static/` without the proxy prefix). Examples and the helpers download use
`/pluginpython/static/examples.html` and `/pluginpython/static/helpers.py` in both
development and production. Configuration help loads logos from the same static
mount and does not require LeTTo resources. The short overview also loads logos from
`/pluginpython/static/`.

## Teaching examples

See [the examples index](examples/README.md) for separate Python and C/C++ examples.
The [Python guide](examples/Python/README.md) covers eleven templates, from printed
output to LeTTo dataset variables, with ten standalone reference solutions.
The Docker build generates an HTML version in the Python plugin resources and the help
links to it. The [C/C++ guide](examples/CPP/README.md) covers functions, stdout and files
with portable student templates, Catch2 tests and reference solutions.
Both configuration dialogs label examples with their folder names and a two-digit number.



## Build and publish Docker images

Run `build.bat` on Windows or `bash build.sh` on Linux (Bash 4+), from any
working directory. By default, both scripts build these images for the local Docker platform:

- `klausstocker/python-cpp-plugin:latest`
- `klausstocker/python-cpp-plugin-jobe:latest`
- `klausstocker/circuit-plugin:latest`

Pass `plugin`, `jobe`, or `circuit` to build and push only that image, for example
`build.bat plugin` or `bash build.sh jobe`. The optional `--no-push` flag can
appear before or after the image argument, for example `bash build.sh jobe --no-push`.
Omit the image argument to build all three images.

Docker must be running with Linux container support. Git supplies the plugin's
build hash. A source archive without `.git` uses `unknown` as the build hash.
The scripts only build and publish; use the installation instructions below to
deploy containers. GitHub is used solely for source code management. All tests,
image builds, and Docker Hub uploads are performed on the local development
computer. The repository has no GitHub Actions workflows.

Without a Git tag directly on `HEAD`, selected images are uploaded as `latest`. With one or more
lightweight or annotated tags on `HEAD`, selected images receive every exact Git
tag and are uploaded to Docker Hub, together with `latest`, after all selected builds
succeed. Older tags on ancestor commits are ignored. Publishing requires a prior
`docker login`. Publishing a tagged release also requires a clean checkout
(including untracked files). Use `--no-push` to build without uploading.
Tags must match `[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}`; incompatible tags fail
before building. Any build, tagging, or upload failure stops the script with a
nonzero exit code. Docker Hub uploads are not atomic across images/tags; after
an interrupted release, rerun from the same checkout.

Build/test without uploading, even on a tagged commit:

```powershell
.\build.bat --no-push
```

```bash
bash build.sh --no-push
```

Publish a release after committing the changes:

```bash
docker login
git tag -a v1.2.3 -m "Release v1.2.3"
bash build.sh                  # Windows: .\build.bat
git push origin v1.2.3         # Records the release tag on GitHub
```

This publishes `:v1.2.3` and `:latest` for all three image repositories. Local scripts build
for the Docker engine's platform by default.

## Circuit plugin

Circuit is an independent LeTTo plugin built on the shared Core. It uses an
SVG editor with locally bundled JointJS and grades in Python. Its palette
includes resistors, potentiometers, capacitors, inductors, diodes, Zener diodes,
NPN and PNP transistors, operational amplifiers, thyristor-style controlled
current valves, voltage and current sources, Input/Output terminals, ports, and ground.
Teachers configure the palette, starter circuit, reference circuit, weights and
tolerances. Students wire terminals and junctions, enter values in SI units, and
can undo or redo edits. A saved submission can also be rendered read-only.

Circuit 1.0 marks the positive pin of voltage sources with a red plus and the
outgoing pin of current sources with a red arrow. Both belong to pin `a` and
follow rotation and mirroring. New sources and capacitors start vertically.
Saved orientations are preserved. See the [Circuit verification report](plugins/circuit/Pruefbericht.md)
for comparisons with the 15 Schaltungslabor examples.

### Local development

Use Python 3.14 and install only Circuit's requirements. From the repository root:

```bash
python -m pip install -r plugins/circuit/requirements.txt
python -m unittest discover -s tests/circuit
PLUGIN_REGISTER_ON_READY=false PLUGIN_DEV_UI=true \
  python -m uvicorn plugins.circuit.main:app --host 127.0.0.1 --port 8210
```

With the standalone development UI enabled, the teacher dialog is available at
`/plugincircuit/dev/config` and the student editor at `/plugincircuit/dev/student`.
The student page also supports `?readonly=true`. These pages use local resources.

### Version 1 circuit and grading contract

- Circuit documents contain `version`, `topology` and `layout`. Topology
  contains components with a kind, optional `label` and optional SI value, junction IDs, and wires
  with component-port or junction endpoints. Layout contains positions,
  rotations in 90° increments, optional component mirroring (`mirrored`),
  optional wire vertices by ID, and an optional `wire_routes` map from wire IDs
  to `orthogonal` or `normal`. Missing modes default to `orthogonal`. The editor
  tries clear straight tracks, elbows and two-bend routes around symbols,
  junctions and captions, preferring fewer crossings, then fewer bends and
  shorter distances. JointJS `manhattan` handles more complex routes.
  Ctrl-click (⌘-click on macOS) selects `normal`, which allows diagonals via
  JointJS `metro`. Clear straight sections between waypoints are simplified.
  The router uses the terminal directions after mirroring and rotation.
  Only user-placed vertices are saved. The JointJS `Vertices` tool edits these
  points on the selected wire. Crossing bridges are visual only. Dragging a
  junction changes its layout position and keeps its electrical connections intact.
- The teacher configuration has `version: 1`, `public`, `solution` and
  `rules`. Students receive the public version, palette (`allowed`), starter circuit
  (`starter`) and flags `edit_labels` and `edit_values` derived from the weights.
  A zero weight hides the corresponding data from students. The editor generates
  generic designators such as R1 and R2 when labels are disabled.
  The answer is a circuit document. SI prefixes affect display and input only.
- Both editors require units for fixed values such as `4.7 kΩ` or `100 nF`.
  The editor stores these as SI numbers. Teachers can also enter `{R1}` for a
  dataset variable or `{=Rf}` for a Maxima result in the starter and solution.
  Circuit resolves these references from `q.vars` and `q.mvars` on load and
  from the current `varsQuestion` on scoring. Missing or incompatible units
  produce an `ANGABEFEHLER_EH` question error. A target unit alone is insufficient.
  Student submissions contain numeric values only. Neither the variable map nor
  the reference circuit is sent to the student editor.
- The internal LeTTo score request supplies `antwort` (or
  `answerDto.answerText`), the complete teacher configuration in `config` and
  the question's maximum in `grade`. Every score is computed from its request.
- Validated wires define nets. Ground symbols share a global reference.
  Crossing wires connect only through an explicit junction. Resistor,
  capacitor and inductor terminals are interchangeable. The terminals on diodes,
  Zener diodes, voltage and current sources, transistors and current valves have distinct roles.
  Potentiometer ends are interchangeable, and port `w` is the wiper. Current
  valves store anode, cathode and gate as ports `a`, `b` and `g`, respectively.
  Operational amplifiers distinguish both inputs, the output and both supply rails,
  and support direct output-to-input feedback.
  Input/Output terminals and ports (`kind: "terminal"`) with `fixed: true` are
  copied from the solution to the starter and retain their identity for grading.
  Ports have one pin `a` and an optional label. A fixed port keeps its public
  name even at zero label weight. Free ports default to `fixed: false`, can
  be placed independently, and have no visible name at zero label weight.
  An electrical match ignores other object IDs,
  layout, wire routing and subdivisions of the same net.
- The default relative weights for inventory, topology, values and labels are 2, 5, 3 and 0.
  Values and case-sensitive labels score only when topology matches. Interchangeable
  components use the highest-scoring consistent assignment for both criteria.
  Numeric comparison uses the greater
  of the absolute SI tolerance and the relative tolerance times the magnitude
  of the reference value. The default relative tolerance is 5%. A search limit
  returns `NichtEntschieden` for unusually ambiguous submissions.

### Circuit image and LeTTo integration

```bash
DOCKER_DEFAULT_PLATFORM=linux/amd64 bash build.sh circuit --no-push
```

On Windows use `build.bat circuit --no-push`. The image name is
`klausstocker/circuit-plugin`. It includes the shared Core and starts one
`CircuitPlugin` container on port 8080. Enable the separate
`yml/docker-service-plugincircuit.yml` in the LeTTo environment and include
`proxy/plugincircuit.conf` in the LeTTo Nginx server block. The combined
Circuit and Programming installation has three containers, including Jobe.

Circuit expects the existing `nw-letto` network. Both Compose projects can use
the same LeTTo `.env` with `TIMEZONE`, `SERVICE_USER_PASSWORD`, `LETTO_SETUP_URI`,
`SERVER_NAME` and `PLUGIN_REGISTER_ON_READY`. Circuit also picks up
`PLUGIN_DEV_UI`, `PLUGIN_MEMORY_LIMIT` and
`PLUGIN_PYTHON_LOG_LEVEL`. Set `CIRCUIT_DEV_UI`, `CIRCUIT_MEMORY_LIMIT` or
`PLUGIN_CIRCUIT_LOG_LEVEL` to override those values for Circuit.

Use `CIRCUIT_IMAGE_TAG` to deploy the Circuit image independently. Set
`CIRCUIT_URI_INTERN` or `CIRCUIT_URI_EXTERN` when Circuit needs a custom
service address. The default external base URL is `https://${SERVER_NAME}/plugincircuit`
(with `localhost` as the fallback host). Set `CIRCUIT_URI_EXTERN` to the full
public plugin base URL when overriding it.
The default internal URL is `http://CircuitPlugin.nw-letto:8080/open`.
Keep the internal `/open` interface on the trusted LeTTo network. Setup
registers Circuit as an internal service. The browser-facing
proxy uses an allowlist for assets, help, ping and public DTO/metadata routes.
Keep the effective `PLUGIN_DEV_UI` value set to `false` on deployed instances.

Circuit runs as UID/GID `10001:10001` with a read-only filesystem and no
volumes. LeTTo receives the editor scripts through `generalinfo`. The plugin
serves JointJS, logos and other assets under `/plugincircuit/static/`.
Docker collects the logs and rotates up to three 2 MB files per container.
When upgrading, deploy the matching image and Compose file together. Existing
exported files and logs on the host are left untouched.

For a local standalone start without LeTTo Setup, create the `nw-letto` Docker
network if needed, set `PLUGIN_REGISTER_ON_READY=false`, and start the Circuit
Compose project. From inside the container, check
`GET http://127.0.0.1:8080/plugincircuit/ping` for `pong` and
`GET http://127.0.0.1:8080/open/pluginlist` for `["Circuit"]`.

## Start or update production services (Linux)

Install `yml/docker-service-pluginpythoncpp.yml` in
`/opt/letto/docker/compose/letto/` and configure the server's `.env` there
as described in the installation section below. Set the desired image tags
directly in the Compose file. Run the startup script from the repository,
or copy it to the server and run it from any directory:

```bash
bash start.sh
# Optional alternative deployment directory:
bash start.sh /path/to/compose-directory
```

The script validates configuration, pulls both images, ensures `nw-letto`
exists, stops the previous plugin and Jobe containers, and recreates them.
It waits up to 180 seconds for healthy containers. A failed pull leaves the
running services untouched; startup failures return a nonzero exit code without
automatic rollback. Persistent volumes and bind mounts are retained. Other
services are not stopped. Docker Compose with `--wait` support is required.
Run with an account that can access Docker; for private repositories, first
run `docker login` as that account.

### Start or update Circuit

Install `yml/docker-service-plugincircuit.yml` alongside the existing LeTTo
`.env` in `/opt/letto/docker/compose/letto/` and include
`proxy/plugincircuit.conf` in the LeTTo Nginx server configuration.
With the existing LeTTo network `nw-letto`, run directly from that directory:

```bash
docker compose -f docker-service-plugincircuit.yml up -d
docker compose -f docker-service-plugincircuit.yml logs -f
```

To compare the variables LeTTo sends during configuration, preview and scoring,
temporarily enable Circuit diagnostics in the deployment directory.

```bash
PLUGIN_CIRCUIT_LOG_LEVEL=DEBUG docker compose -f docker-service-plugincircuit.yml up -d circuitplugin
docker compose -f docker-service-plugincircuit.yml logs -f circuitplugin 2>&1 | grep -F 'plugin-circuit.variables'
```

Compare `mvars` on `/open/loadplugindto` and `/open/setconfigurationdata`
with `varsQuestion` on `/open/score`. Each DEBUG entry uses the incoming
`X-Request-ID` if valid or a locally generated ID. The logger lists up to
64 variable names and recognized units per set. It omits values, formulas,
answers and credentials. `missing` means the set is absent, `[]` means it is empty.
`unitless` is normal for factors such as `gain`. The score request has no
dataset number. Its question ID is available only with a matching plugin tag.
After testing, run the same `up -d circuitplugin` command without the inline
override to restore the configured level (normally `INFO`).

In a dedicated directory with the file named `compose.yaml`, use
`docker compose up -d`. No initialization script or host directories are required.
For updates, pull the desired image before running `up` again.
The optional startup script also creates the network if missing and waits for
the health check:

```bash
bash start-circuit.sh
# Optional alternative deployment directory:
bash start-circuit.sh /path/to/compose-directory
```

The script pulls the image selected by `CIRCUIT_IMAGE_TAG` (`latest` by default)
before recreating only `circuitplugin`. A failed health check returns a nonzero exit code and
prints the Circuit logs. Use the same Compose project name as the existing
deployment when updating.

## Free Docker disk space

Run `docker-cleanup.bat` on Windows or `bash docker-cleanup.sh` on Linux.
Type `DELETE` at the prompt, or pass `--yes` for unattended execution.

These scripts affect **all projects on the Docker engine targeted by your Docker
settings**: they stop and remove all containers, prune all unused images, and
clear the selected builder's cache. Removing containers is necessary to free
their images and also deletes container logs and writable container data.
Volumes and bind-mounted files are preserved. Other Buildx builders may retain
their own caches. Avoid concurrent builds or container creation during cleanup.

The scripts stop on errors and print `docker system df` after completion.
Recreate services using Compose afterwards. On Docker Desktop, freed space
inside its virtual disk may not immediately reduce the disk file's host size.

### Lokaler Test unter Windows (PowerShell)

Die folgenden Befehle sind für **PowerShell** und setzen Docker Desktop im
Linux-Container-Modus voraus. Sie laden die veröffentlichten Images herunter,
richten das externe Netzwerk ein und starten beide Container. Die Uploads
liegen lokal unter `.docker-test/images/pluginpython/files`.

```powershell
cd C:\Pfad\zu\plugin-python

docker version
docker compose version

docker pull klausstocker/python-cpp-plugin:latest
docker pull klausstocker/python-cpp-plugin-jobe:latest

@"
SERVER_NAME=localhost
SERVICE_USER_PASSWORD=test-user-password
LETTO_SETUP_URI=http://localhost:8096
LETTO_PLUGIN_URI_EXTERN=http://localhost:8209/pluginpython
VOLUME_IMAGES=../.docker-test/images
"@ | Set-Content -Encoding ascii .env.docker-local

docker network inspect nw-letto *> $null
if ($LASTEXITCODE -ne 0) { docker network create nw-letto }

docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml config
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml pull
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml up -d --no-build
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml ps
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml logs --tail 100

curl.exe http://localhost:8209/ping
curl.exe http://localhost:4000/

docker inspect PythonCppPlugin --format '{{.Config.Image}}'
docker inspect PythonCppPlugin-jobe --format '{{.Config.Image}}'
```

Der erste Aufruf sollte `pong` liefern. Die beiden `docker inspect`-Befehle
sollten `klausstocker/python-cpp-plugin:latest` beziehungsweise
`klausstocker/python-cpp-plugin-jobe:latest` ausgeben. Der Plugin-Healthcheck
hat eine Startphase von 90 Sekunden; direkt nach dem Start kann der Status daher
zunächst `starting` sein.

Status und Logs können später erneut geprüft werden:

```powershell
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml ps
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml logs --follow
```

Aufräumen nach dem Test:

```powershell
docker compose --env-file .env.docker-local -f yml/docker-service-pluginpythoncpp.yml down
docker network rm nw-letto
Remove-Item .env.docker-local -ErrorAction SilentlyContinue
```

`docker network rm nw-letto` darf ausgelassen werden, wenn andere lokale
LeTTo-Container dieses Netzwerk verwenden. Die Datei `.env.docker-local`
enthält nur Testwerte; echte Passwörter dürfen nicht eingecheckt werden.

## Installation am LeTTo-Server

Die folgenden Befehle werden auf dem Linux-Server ausgeführt. Bei Ausführung
ohne `root` muss je nach Installation `sudo` vor die Docker- und
Dateisystembefehle gesetzt werden.

Zuerst die Compose-Datei aus dem ausgecheckten Repository installieren und die
benötigten Verzeichnisse anlegen:

```bash
install -d /opt/letto/docker/compose/letto
cp yml/docker-service-pluginpythoncpp.yml /opt/letto/docker/compose/letto/
cd /opt/letto/docker/compose/letto
```

Falls die Variablen nicht bereits zentral gesetzt werden, eine `.env`-Datei
neben der Compose-Datei erstellen und die Beispielwerte anpassen:

```bash
cat > .env <<'EOF'
SERVER_NAME=letto.example.org
SERVICE_USER_PASSWORD=BITTE_AENDERN
TIMEZONE=Europe/Berlin
LOCALE=de_DE.UTF-8
EOF
chmod 600 .env
```

### Upload-Verzeichnis und Start über LeTTo

Beim Start mit `docker compose up` richtet der kurzlebige Dienst `upload-init`
die Rechte für `/opt/letto/docker/storage/images/pluginpython/files` ein.
Wenn `VOLUME_IMAGES` gesetzt ist, liegt das Verzeichnis entsprechend unter
`$VOLUME_IMAGES/pluginpython/files`. Beide Dienste binden nur diesen Ordner
unter `/data/files` ein.

Für eine bestehende Installation die aktualisierte Compose-Datei in LeTTo
übernehmen und das Compose-Projekt mit `up -d` starten. Ein alleiniger Neustart
des vorhandenen Containers führt die Einrichtung nicht aus.

`upload-init` verwendet das Plugin-Image ohne Netzwerk und setzt als root
mit den Rechten `CHOWN` und `FOWNER` ausschließlich den Ordner auf
`10001:10001` und Modus `0700`. Vorhandene Dateien bleiben unverändert und
müssen für UID 10001 lesbar sein. Der Plugin-Dienst startet erst nach
erfolgreicher Einrichtung. `Exited (0)` ist für `upload-init` der normale
Endzustand. Bei Fehlern hilft `docker compose -f docker-service-pluginpythoncpp.yml logs upload-init`.

```bash
docker network inspect nw-letto >/dev/null 2>&1 || docker network create nw-letto
docker compose -f docker-service-pluginpythoncpp.yml config --quiet
docker compose -f docker-service-pluginpythoncpp.yml pull
```

### Nur bei zwischenzeitlicher Nutzung von `plugin-files`

Wer immer das bisherige Serververzeichnis verwendet hat, kann direkt zum
Start springen. Andernfalls vor dem Neuerstellen des Containers die Uploads
aus dem Docker-Volume übernehmen. Den Namen am bisherigen Container prüfen.
Wenn der erste Befehl keinen Volume-Namen liefert, zuerst den Speicherort klären.

```bash
docker inspect PythonCppPlugin --format '{{range .Mounts}}{{if eq .Destination "/data/files"}}{{.Name}}{{end}}{{end}}'
```

Den ermittelten Namen einsetzen. Die Kopie lässt das Volume unverändert,
überspringt identische Dateien und bricht bei Namenskonflikten ab. In diesem
Fall den Konflikt vor dem Start klären.

```bash
volume=python-cpp-plugin_plugin-files
docker volume inspect "$volume" >/dev/null &&
docker compose -f docker-service-pluginpythoncpp.yml stop pythoncppplugin &&
docker compose -f docker-service-pluginpythoncpp.yml run --rm --no-deps upload-init &&
docker compose -f docker-service-pluginpythoncpp.yml run --rm --no-deps -T \
  --volume "$volume:/legacy:ro" --entrypoint python pythoncppplugin - <<'PY'
from pathlib import Path
import re
from filecmp import cmp
from shutil import copyfileobj
for src in Path('/legacy').iterdir():
    if not re.fullmatch(r'[A-Fa-f0-9]{32}(?:_[A-Za-z0-9._-]+)?', src.name):
        continue
    if src.is_symlink() or not src.is_file():
        continue
    dst = Path('/data/files') / src.name
    if dst.exists() and cmp(src, dst, shallow=False):
        continue
    with src.open('rb') as source, dst.open('xb') as target:
        copyfileobj(source, target)
PY
```

### Beide Dienste starten

```bash
docker compose -f docker-service-pluginpythoncpp.yml up -d
```

Status, verwendete Images und Logs prüfen:

```bash
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml ps
docker inspect PythonCppPlugin --format '{{.Config.Image}}'
docker inspect PythonCppPlugin-jobe --format '{{.Config.Image}}'
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml logs --tail=100
```

Die lokalen Endpunkte testen:

```bash
curl --fail http://localhost:8209/ping
curl --fail http://localhost:4000/
```

Der erste Befehl muss `pong` liefern. Beim Aktualisieren auf neu veröffentlichte
Images genügen folgende Befehle:

```bash
cd /opt/letto/docker/compose/letto
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml pull
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml up -d --no-build
docker image prune -f
```

### Sauberer Neu-Download auf dem Produktionsserver

Wenn die beiden Container zuerst gestoppt und **alle lokal vorhandenen Images
dieser beiden Repositories** entfernt werden sollen, die folgenden Befehle
verwenden. Die Befehle löschen keine Volumes und keine Daten unter
`/opt/letto/docker/storage`:

```bash
cd /opt/letto/docker/compose/letto

docker compose --env-file .env -f docker-service-pluginpythoncpp.yml down --remove-orphans

for image_id in $(docker image ls \
  --filter 'reference=klausstocker/python-cpp-plugin*' \
  --quiet | sort -u); do
  docker image rm "$image_id"
done

docker image prune -f

docker compose --env-file .env -f docker-service-pluginpythoncpp.yml pull
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml up -d --no-build --force-recreate
```

Danach prüfen, ob beide Container die neu heruntergeladenen Images verwenden
und erfolgreich antworten:

```bash
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml ps
docker inspect PythonCppPlugin --format '{{.Config.Image}} {{.Image}}'
docker inspect PythonCppPlugin-jobe --format '{{.Config.Image}} {{.Image}}'
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml logs --tail=100
curl --fail http://localhost:8209/ping
curl --fail http://localhost:4000/
```

Auf einem Server mit weiteren Docker-Anwendungen nicht `docker system prune -a`
oder `docker volume prune` verwenden: Diese Befehle können Images,
Build-Caches oder Daten anderer Anwendungen löschen. Der oben verwendete
Repository-Filter begrenzt das Löschen auf die beiden Plugin-Python-Images.

Zum Stoppen und Entfernen der beiden Container, ohne die persistenten Daten zu
löschen:

```bash
cd /opt/letto/docker/compose/letto
docker compose --env-file .env -f docker-service-pluginpythoncpp.yml down
```

Sind die Docker-Hub-Repositories nicht öffentlich, muss vor `pull` einmal
`docker login` ausgeführt werden.

* Proxy Konfiguration:
  * kopiere proxy/pluginpythoncpp.conf in /opt/letto/docker/proxy/ am LeTTo-Server
  * entferne die alte pluginpython.conf, damit die location-Blöcke nicht doppelt geladen werden
  * falls nginx die Datei ausdrücklich per include lädt, ändere den Dateinamen dort ebenfalls; bei einem *.conf-Include ist keine Änderung nötig
  * prüfe vor dem Reload: docker exec letto-proxy nginx -t
  * restarte den Proxy (docker restart letto-proxy)
* Der Plugin-Dienst läuft mit UID/GID `10001:10001` und schreibgeschütztem
  Root-Dateisystem. Uploads unter `/data/files` liegen auf dem Host in
  `pluginpython/files` unterhalb von `VOLUME_IMAGES`.
  Für temporäre Dateien steht ein 64-MiB-tmpfs unter `/tmp` bereit.
  Statische Ressourcen liefert der Dienst direkt aus dem Image aus.
  Logs sind mit `docker compose -f docker-service-pluginpythoncpp.yml logs pythoncppplugin` abrufbar.
  Diese Einstellungen gelten nur für das Plugin. Jobe läuft separat.

## Tests ausfuehren

Die Tests laufen vom Projektverzeichnis mit den Abhaengigkeiten aus
`requirements.txt`. Es werden keine Testimages gebaut und keine zusaetzlichen
Docker-Container gestartet. Fuer die Jobe-Integrationstests muss der regulaere
Projekt-Jobe auf `localhost:4000` laufen. Die Formatter-Integrationstests nutzen
die Endpunkte des regulaeren Plugins auf `http://localhost:8209`;
`PLUGIN_TEST_SERVER` kann dessen Basis-URL anpassen.

| Tests | Zweck | Voraussetzung |
| --- | --- | --- |
| `test_formatting` | Authentifizierung, Format-Konfiguration, Fehlerbehandlung und Compiler-Flags | Python; Integrationstests nutzen regulaeres Plugin und Projekt-Jobe |
| `test_cpp_entrypoint` | Studentisches `main` beim Run ausfuehren, bei Catch2 ausschliessen | Projekt-Jobe per HTTP |
| `test_check_catch2` | Bewertung, Compilerfehler, Zeitlimits und Testobjekt-Cache | Python; Integrationstests nutzen Projekt-Jobe |
| `test_cpp_plugin` | C/C++-Endpunkte, Beispiele, Registrierung und statische Ressourcen | Python; Integrationstests nutzen Projekt-Jobe |
| `test_cpp_dataset` | Dataset-Header fuer Lehrertests, studentische Werte bei Bewertung und Header-Downloads | Python; Integrationstests nutzen Projekt-Jobe |
| `test_endpoints`, `test_question_examples`, `test_score`, `test_dataset`, `test_dev_ui` | Python-Endpunkte, Beispielabgaben, Bewertung und Entwicklungsdialog | Python, kein Docker |
| `test_jobe`, `test_jobe_compiled` | Python/C/C++-Ausfuehrung, Uploads und CPU-Zeitlimits | Projekt-Jobe |

```powershell
py -m unittest discover -s tests -v
py -m unittest discover -s tests/circuit -v
node --test tests/*.js
```

Ruff und clang-format werden ueber die Plugin-Endpunkte geprueft, ohne lokale
Formatter-Installation oder uebersprungene Tests. Die Unit-Tests fuer Endpunkte
und Konfiguration verwenden Mocks und laufen ohne gestartetes Plugin.

Die Tests benoetigen keinen Browser und keine Ace-Testdatei. UI-Verhalten wie
Ace Undo und gleichzeitige Eingaben wird bei der Entwicklung manuell geprueft.

## C/C++ Dataset-Variablen

Catch2-Lehrertests koennen `dataset.h` einbinden. C und C++ verwenden dieselbe
Name/Wert-Tabelle `DATASET_VARIABLES` und `dataset_get("name")`, das
`const variable *` oder `NULL` liefert. `variable` hat `float value` und
`const char *unit`; `DATASET_VARIABLE_COUNT` gibt die Anzahl der Variablen an.
Auch C-Lehrertests laufen als C++.

Die Header werden automatisch hochgeladen. Lehrer koennen die gemeinsame
`helpers.h` ueber die C/C++-Hilfe herunterladen. `dataset.h` wird fuer jede
Bewertung aus den aktuellen studentischen `varsQuestion` erzeugt. Bei den
Lehrerbuttons check/score kommen die Vorschauwerte aus der Frage zum Einsatz.
Numerische Werte werden als `float` gespeichert, Einheiten als UTF-8-Strings;
ohne Dataset bleibt die Tabelle leer. Nichtnumerische Werte oder Werte
ausserhalb des `float`-Wertebereichs werden mit einer Fehlermeldung abgewiesen.

Studentenfunktionen verwenden normale Parameter, keine Dataset-Imports. Run und
Compile erhalten keine `dataset.h`; auch eine gleichnamige hochgeladene Datei
wird dort ausgeschlossen. `helpers.h` und `dataset.h` fuer Lehrertests werden
automatisch bereitgestellt und ersetzen gleichnamige Aufgabendateien.

## Jobe-Integrationstests fuer C und C++

Voraussetzung ist ein laufender Jobe-Container auf `localhost:4000`.

```powershell
py -m unittest tests.test_jobe tests.test_jobe_compiled -v
```

Die C/C++-Tests pruefen Sprach-IDs und Compiler-Versionen, stdout,
Compilerfehler, Laufzeitabbruch, CPU-Zeitlimits, das Lesen und Schreiben von
Dateien sowie hochgeladene Header und zusaetzliche Quelldateien. Die
Sprachunterstuetzung wird vorausgesetzt; fehlende Sprachen lassen die Tests
fehlschlagen.

Im geprueften Entwicklungscontainer sind `c` und `cpp` mit GCC/G++ 13.3.0
verfuegbar. Jobe verwendet fuer C standardmaessig C99; explizite C17- und
C++17-Optionen funktionieren ueber `parameters.compileargs`. Eine weitere
Quelldatei kann ueber `parameters.linkargs` mitkompiliert werden. Der Python-
Wrapper bietet diese Compiler-/Linkeroptionen derzeit noch nicht an.
Die getrennte C-Kompilierung mit anschliessendem Linken gegen einen C++-
Catch2-Runner wird durch die unten beschriebenen Catch2-Tasks umgesetzt.

Ein Programm mit Exitcode 1 wird von diesem Jobe als erfolgreich ausgefuehrt
gemeldet; ein Abbruch mit `abort()` liefert dagegen Outcome 12. Catch2-
Testergebnisse muessen deshalb spaeter anhand des Testreports bewertet werden.

## Catch2 fuer C- und C++-Funktionstests

Das Jobe-Dockerfile installiert die feste stabile Version
[Catch2 3.16.1](https://github.com/catchorg/Catch2/releases/tag/v3.16.1).
Catch2 und der Test-Runner werden beim Image-Build vorkompiliert; Compiler und
CMake fuer den Catch2-Build bleiben im separaten Build-Stage.

```powershell
docker build -f jobe/Dockerfile -t klausstocker/python-cpp-plugin-jobe:1.0.0 .
```

Nach dem Neuaufsetzen des Jobe-Containers mit diesem Image bietet Jobe
zusaetzlich die internen Sprach-IDs `catch2c` und `catch2cpp` an.
`shared.check_catch2.check_catch2` akzeptiert als Abgabesprache `c` oder `cpp`:

```python
from shared.check_catch2 import check_catch2

result = check_catch2(
    "localhost:4000",
    "int calculate_sum(int a, int b) { return a + b; }",
    '''#include <catch2/catch_test_macros.hpp>
extern "C" { int calculate_sum(int, int); }
TEST_CASE("sum") { REQUIRE(calculate_sum(2, 3) == 5); }
''',
    language="c",
)
assert result.wasSuccessful()
```

C-Abgaben werden separat mit GCC als C17 kompiliert; Testcode ist C++17 und
deklariert C-Funktionen mit `extern "C"`. Bei C++-Abgaben entfaellt `extern "C"`.
Abgaben und Testcode definieren kein eigenes `main`; dieses liefert der
vorkompilierte Runner. Hochgeladene Header und Datendateien sind ueber `files`
verfuegbar. Kompilierung, Linken und Ausfuehrung erfolgen in Jobe-Sandboxes.

Der XML-Report wird getrennt von studentischem stdout erzeugt und in ein
`CheckResult` umgewandelt. Bewertet werden Testfaelle (`TEST_CASE`), keine
einzelnen Assertions. Compiler-/Linkerfehler, Laufzeitabbruch, Zeitlimit und
fehlende oder leere Reports liefern Fehler statt einer erfolgreichen Bewertung.
Die Sprachauswahl in den Plugin-Endpunkten und im Dialog folgt separat.

```powershell
py -m unittest tests.test_check_catch2 -v
```

Die Tests verwenden den regulaeren Projekt-Jobe auf `localhost:4000`.
`JOBE_TEST_SERVER` kann dessen Adresse bei einem anderen Port oder Host anpassen;
ein separater Testcontainer oder ein spezielles Testimage ist nicht erforderlich.

### Laufzeiten messen

Catch2 ist in jedem Build des Jobe-Dockerfiles enthalten. Der Build prueft
Bibliothek, Header, Runner und Jobe-Tasks; es ist keine Installation nach dem
Containerstart erforderlich. Aenderungen am laufenden Container allein gehen
bei dessen Neuerstellung verloren, daher fuer dauerhafte Updates das Image
mit `build.bat jobe --no-push` bauen und den Jobe-Container neu erstellen.

```powershell
py scripts/benchmark_jobe_cpp.py --runs 5
```

Der Benchmark speichert Einzelmessungen und die zurueckgegebenen XML-Reports
in `artifacts/jobe_cpp_timings.json`. `--server localhost:4001` und
`--output anderer-pfad.json` passen Server und Ausgabedatei an.
Alle Zeitangaben in der JSON-Datei sind Sekunden; die Konsolentabelle zeigt
Millisekunden. Es gibt keinen zusaetzlichen Download beliebiger Ergebnisdateien:
Der Catch2-XML-Report wird als Teil von Jobe-stdout zurueckgegeben und lokal gespeichert.

| Messung | Umfang |
| --- | --- |
| `total_client_seconds` | Von `run_test` inklusive Datei-Uploads bis zur empfangenen und dekodierten Antwort |
| `upload_and_verify_seconds` | Datei-Uploads und deren HEAD-Pruefungen inklusive kleiner Vorbereitungsarbeit |
| `run_request_seconds` | POST `/runs` bis zur empfangenen und dekodierten Antwort |
| `answer_compile_wall_seconds` | GCC/G++-Aufruf zum Kompilieren der Abgabe in eine Objektdatei |
| `test_compile_wall_seconds` | G++-Aufruf zum Kompilieren der Catch2-Testdatei |
| `link_wall_seconds` | Separater G++-Linkeraufruf mit vorkompiliertem Runner und Catch2 |
| `compile_sandbox_wall_seconds` | Alle drei Compiler-/Linkerphasen samt Python-Treiber und Sandbox-Verwaltung |
| `test_run_wall_seconds` | Catch2 `Session::run`, inklusive Framework und XML-Reporter, ohne Prozessstart |
| `execute_sandbox_wall_seconds` | Gesamte Ausfuehrungsphase inklusive Sandbox, Prozessstart und Reportausgabe |

Die drei Compiler-/Linkerphasen liefern zusaetzlich `*_cpu_seconds`, gemessen
ueber die vom Betriebssystem erfasste Benutzer- und System-CPU-Zeit ihrer
Kindprozesse. Die anderen Angaben sind monotone Wall-Clock-Zeiten. Die
Messbereiche ueberlappen; sie duerfen nicht alle addiert werden. Die Differenz
zwischen POST-Zeit und beiden Sandbox-Zeiten enthaelt unter anderem
HTTP-Verarbeitung, Arbeitsplatzvorbereitung und Aufraeumen, keine isolierte
Netzwerkzeit. Fehlgeschlagene Phasen liefern nur die bis dahin vorhandenen
Messungen; bei hartem Sandbox-Abbruch koennen innere Messungen fehlen.

Eine erste lokale Messung mit zwei sehr kleinen C++-Testfaellen ergab nach
dem ersten Lauf etwa 0,65 bis 0,68 Sekunden insgesamt. Der Median von drei
Laeufen lag bei etwa 17 ms fuer Abgabekompilierung, 360 ms fuer Testkompilierung,
117 ms fuer Linken und 0,44 ms fuer Catch2 selbst. Der erste Lauf dauerte
1,72 Sekunden; diese Werte sind eine lokale Baseline, kein Geschwindigkeitsversprechen.

### Cache fuer Catch2-Testobjekte

Jobe speichert erfolgreich kompilierte Testobjekte in `/var/cache/jobe/catch2`.
Der Docker-Entrypoint leert dieses Verzeichnis bei jedem Containerstart,
auch bei `docker restart`. Es wird kein Volume benoetigt und kein Versionsschluessel
verwendet. Fuer einen neuen Compiler oder eine neue Catch2-Version muss der
Container mit dem entsprechenden Image neu erstellt werden.

Jede Abgabe kann einen Cache-Miss fuellen; ein vorheriger Aufruf im Lehrer-Dialog
ist nicht erforderlich. Der SHA-256-Schluessel umfasst Testquelle und Dateinamen,
Test-Compilerflags, die vom Praeprozessor gefundenen lokalen Includes und alle
weiteren hochgeladenen Hilfsdateien. Aenderungen an Hilfsdateien duerfen deshalb
auch dann eine Neukompilierung ausloesen, wenn die Datei nicht verwendet wird.
Abgabeinhalte werden nur dann mitgehasht, wenn die Tests die Abgabedatei selbst
inkludieren. Andernfalls koennen verschiedene Abgaben dasselbe Testobjekt nutzen.

Abgabeobjekt und ausfuehrbares Programm werden immer neu erstellt. Bei unbekannten
externen Includes, zeitabhaengigen Makros oder nicht verfuegbarem Cache wird
konservativ neu kompiliert. Fehlerhaftes Linken mit einem gecachten Objekt wird
einmal mit frisch kompiliertem Testobjekt wiederholt. Eine fehlerhafte Kompilierung bzw. ein fehlerhaftes
Linken fuellt den Cache nicht. Assertion-Fehler im anschliessenden Testlauf
verhindern dagegen nicht die Wiederverwendung des korrekt gebauten Testobjekts.

Jobe verwaltet Cache-Locks und publiziert Objekte atomar vor der Ausfuehrung
studentischen Codes. Die Sandbox hat nur Lesezugriff auf den gemeinsamen Cache.
Parallele Abgaben mit identischem Schluessel teilen sich die erste Kompilierung.
Die erste Version hat keine Groessenbegrenzung; der Cache wird beim Start geleert.

`RunResult.timings` enthaelt `test_cache_hit` und die Zeit fuer die
Abhaengigkeitsanalyse (`test_cache_key_wall_seconds`). Bei einem Treffer sind
Testkompilierungszeiten null; Cache-Pruefung, Kopieren, Abgabekompilierung und
Linken kosten weiterhin Zeit. Der Benchmark speichert den Trefferstatus pro Lauf.

## Wichtige Endpoints
- `GET /ping`  → `pong`
- `GET /pluginpython/open/ping` → `pong`
- `GET /info` und `GET /pluginpython/open/info` → `ServiceInfoDTO`

Interne Plugin-API (wie Java `@RequestMapping("/open")`):
- `GET  /open/pluginlist`
- `GET  /open/generalinfolist`
- `POST /open/generalinfo` (Body ist **String** wie in Java)
- `POST /open/gethtml`
- `POST /open/angabe`
- `POST /open/image`
- `POST /open/imageurl`
- `POST /open/loadplugindto`
- `POST /open/score`
- ...

Für Proxy-Setups wird zusätzlich derselbe Satz unter `/pluginpython/open/*` angeboten.

Externe Open-API (wie Java `@RequestMapping("/pluginpython/api/open")`):
- `GET  /pluginpython/api/open/pluginlist`
- `GET  /pluginpython/api/open/generalinfolist`
- `POST /pluginpython/api/open/generalinfo`
- `POST /pluginpython/api/open/reloadplugindto`


## Build-/Commit-Anzeige im Konfigurationsdialog
- Die Konfigurationsdialoge von Python und C++ vergleichen im Tab `Configuration` den eingebetteten Skript-Hash mit dem Build-Hash des jeweiligen Backends.
- Circuit zeigt die Plugin-Version und die Hashes beider Skripte und des Servers ausschließlich im Tab `Configuration` der Lehrkraft. Abweichungen werden rot markiert. Der Docker-Build setzt den Commit in beide Circuit-Skripte ein. Version und Server-Hash kommen von `GET /plugincircuit/buildhash`. Schülereditor, Vorschau und Ergebnis laden keine Build-Informationen.
- Der JavaScript-Wert steht als String direkt in `plugins/programming/resources/plugins/Python/PythonConfigScript.js` (`PYTHON_CONFIG_SCRIPT_COMMIT_HASH`) und wird nicht vom Python-Backend in die JavaScript-Parameter injiziert; der Backend-Endpunkt liest denselben Build-Wert aus `PLUGIN_BUILD_HASH`.
- Automatische Aktualisierung:
  1. `build.bat` läuft relativ zu seinem eigenen Verzeichnis (`%~dp0`) und fragt Git nur ab, wenn dort `.git` existiert. Dadurch wird `fatal: Needed a single revision` vermieden, wenn das Skript außerhalb eines Git-Checkouts liegt.
  2. Wenn Git verfügbar ist, verwendet `build.bat` `git -C "%~dp0." rev-parse --short HEAD`; ohne `.git` nutzt es `unknown`. Der Wert wird als Docker-Build-Argument `PLUGIN_BUILD_HASH` übergeben.
  3. Das Dockerfile ersetzt beim Image-Build den String in der kopierten `PythonConfigScript.js`, sodass die ausgelieferte JavaScript-Datei den Build-Commit direkt enthält.
- Bei einem direkten lokalen Docker-Build muss `PLUGIN_BUILD_HASH` entsprechend übergeben werden.

## Absicherung der Code-Execution-Endpunkte
- Betroffene Endpunkte: Ausführung, Formatierung, Prüfung und Bewertung unter `/pluginpython/`, `/plugincpp/` und `/pluginsql/`.
- Optional aktivierbar über Umgebungsvariablen:
  - `PLUGIN_EXEC_REQUIRE_TOKEN` ist standardmäßig `true` (Prüfung ist damit standardmäßig aktiv).
- Token-Quelle:
  - Das Service erzeugt beim Start automatisch ein neues `EXEC_TOKEN` (zufällig, pro Prozessstart neu).
  - Der gemeinsame REST-Client lädt das Token bei Bedarf über `/exectoken`. Parallele Aufrufe desselben Dialogs teilen die Token-Abfrage. Nach einem Fehlschlag kann die nächste Aktion erneut anfragen.
  - Mit Config-Secret fragt der Lehrerdialog per POST an und sendet das Secret im Body. Dialoge ohne Secret fragen per GET an. Read-only-Ansichten fragen keinen Token an. Der Client hält das Token im Arbeitsspeicher des Dialogs.
- Übergabe des Tokens:
  - Bevorzugt: `Authorization: Bearer <token>`
  - Alternativ: Header `X-Plugin-Token: <token>`
- Die Endpunkte akzeptieren Tokens ausschließlich in HTTP-Headern. Externe Aufrufer, die bisher einen Query-Parameter verwendet haben, müssen auf einen der beiden Header umstellen.
- Die JavaScript-Clients senden den geladenen Token auch bei Datei-Downloads automatisch als Bearer-Token.

## Schülerfeedback und Lehrerdetails

Fehler aus Schülercode behalten ihre Originaldiagnose einschließlich Zeilennummern;
Python-Tracebacks enthalten nur die Stellen im Schülercode. SQL meldet Fehler der
Schüleranweisungen ohne den generierten Python-Wrapper. Vorgesehene Rückmeldungen
lassen sich in Python mit dem `msg`-Argument einer unittest-Assertion formulieren.
Automatische Assertion-Differenzen, Testnamen, Datensatzwerte und interne
Tracebacks werden nicht als Schülerfeedback übernommen. Eigenständig vom
Schülerprogramm ausgegebene Texte werden nicht gefiltert.

Bei Fehlern in Lehrertests, SQL-Preparation, Hilfsdateien oder Aufgabeneinstellungen
erscheint „Die Aufgabe kann derzeit nicht bewertet werden. Bitte die Lehrkraft
informieren.“ Technische Störungen erhalten eine entsprechende neutrale Meldung.
Die Bewertungsantwort setzt `status: NotScored`; `punkteIst: 0` ist dann nur der
numerische Platzhalter des bestehenden DTO, keine abgeschlossene Nullbewertung.
**Die Behandlung von `NotScored` muss bei der LeTTo-Integration geprüft werden.**
Unklar zuordenbare Fehler bleiben privat und unbewertet, insbesondere Abbrüche
während gemeinsamer Testausführung, C/C++-Linkerfehler und nicht zuordenbare
C++-Exceptions. Normale fehlgeschlagene Assertions bleiben bewertete Ergebnisse.

Der Konfigurationsdialog fordert seinen Lehrertoken selbst beim Backend an:

- Der Plugin-Prozess erzeugt beim Start je ein zufälliges Secret für Python,
  C++ und SQL im Arbeitsspeicher. Die Konstante `*_CONFIG_TEACHER_SECRET`
  im jeweiligen Config-Script aktiviert die Erzeugung mit dem Platzhalter
  `__GENERATE_AT_STARTUP__`. Ein leerer String deaktiviert sie.
- Der Lehrerdialog erhält das Secret in `PluginConfigDto.params.teacherSecret`
  und sendet es per `POST /exectoken` im JSON-Feld `secret`. Das statische
  JavaScript und das Schüler-DTO enthalten kein Secret. Fehlende oder ungültige
  Secrets und `GET /exectoken` ergeben einen Schülertoken.
- Beide Dialoge senden ihren Token als `Authorization: Bearer ...`. Nach einem
  Neustart die Dialoge neu laden. Bewertungs-DTOs enthalten nur öffentliches Feedback.

**Zugriffsschutz** hängt vom Zugriff auf die Konfigurationsendpunkte ab.
Wer den Lehrerdialog über die interne API abrufen kann, kann auch einen
Lehrertoken anfordern. Den Zugriff auf interne Endpunkte auf vertrauenswürdige
Dienste beschränken und `PLUGIN_DEV_UI` in Produktion deaktiviert lassen.

Plugin- und Jobe-Image müssen neu gebaut und die Container neu erstellt werden:
Der C/C++-Compilerwrapper übermittelt jetzt den fehlgeschlagenen Kompilierungsschritt.
Mit einem alten Jobe-Image werden unklar zuordenbare Diagnosen sicher zurückgehalten.
