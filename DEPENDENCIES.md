# Dependencies and upgrades

Versions reviewed against PyPI, npm and upstream releases on 2026-12-20.
This upgrade updates Python, Debian security libraries and the common Python
service dependencies. The existing execution, grading, formatting and browser
tool pins are retained for a later upgrade. Install with Python 3.14.
Rebuild the Programming and Circuit images with a fresh base image and check
the installed packages with `python -m pip check`. Jobe is maintained separately.

Python, C++ and SQL share the Programming service. Jobe is the separate execution
service for student code and teacher tests. The table distinguishes where each
dependency is installed or loaded; installation in the plugin service does not
make a library available to student code in Jobe.

| Dependency | Version | Installed / used by |
| --- | --- | --- |
| Python | 3.14.11, Debian 13.8 Trixie slim | Programming and Circuit images |
| OpenSSL | 3.5.10, Debian `3.5.10-1~deb13u1` | Programming and Circuit images |
| zlib | Debian `1:1.3.dfsg+really1.3.1-1+deb13u1` | Programming and Circuit images |
| Python | 3.14.4, Ubuntu package 3.14.4-1ubuntu0.2 | Jobe: Python/SQL execution and system tooling |
| SQLite | 3.46.1, Ubuntu package 3.46.1-9ubuntu0.5, verified 2026-12-20 | Jobe: Python `sqlite3` module for Python/SQL execution |
| GCC / G++ | 15.2.0, Ubuntu package 15.2.0-16ubuntu1 | Jobe: C/C++ compilation |
| FastAPI | 0.168.3 | Plugin service |
| Uvicorn, standard extras | 0.58.0 | Plugin service |
| Pydantic | 2.14.4 | Plugin service |
| Pillow | 13.0.0 | Plugin service |
| HTTPX2 | 2.18.1 | Plugin service |
| python-multipart | 0.0.37 | Plugin service |
| Jinja2 | 3.1.6 | Plugin service |
| MarkupSafe | 3.0.4 | Plugin service |
| itsdangerous | 2.2.0 | Plugin service |
| Pylint | 4.1.2 | Plugin service: Python linting; also installed in Jobe's Python environment |
| NumPy | 2.5.4 | Plugin service and Jobe: Python library available to student code and teacher tests |
| Markdown | 3.11.4 | Plugin service |
| Ruff | 0.17.0 | Plugin service: Python formatting, including SQL teacher tests |
| clang-format | 23.1.3 | Plugin service: C/C++ formatting |
| sqlparse | 0.6.0 | Plugin service: SQL formatting |
| tzdata | 2026.6 | Local development on Windows only; Linux images use OS timezone data |
| Catch2 | 3.16.1 | Jobe: C++ teacher tests for C/C++ answers |
| {fmt} | Ubuntu `libfmt-dev` 10.1.1+ds1-4build1, verified 2026-10-31 | Jobe: C++ answers and teacher tests |
| plugintools.js | Unversioned supplied snapshot, integrated 2026-11-16 | Browser: bundled LeTTo environment helpers |
| Ace | 1.44.0 | Browser: bundled and served by the plugin service |
| jQuery | 4.0.0 | Browser: official CDN in the standalone development dialog; supplied by the host in LeTTo |

The AMD64 Programming and Circuit images were built and verified on 2026-12-20.
Their resolved web-stack dependencies include Starlette 1.11.2, pydantic-core
2.50.5 and httpcore2 2.18.1. Both images passed `pip check`; the native package
versions above were read from the built images.

`requirements.txt` is shared by local development and the plugin image.
The internal `letto-pluginpython-shared` package is version 0.1.0 and requires
Python 3.14+. Its runtime dependency pins in `pyproject.toml` match the relevant
entries here; update both files when upgrading those tools. Hatchling 1.33.0
(build-time only, checked on PyPI on 2026-11-28) builds the package and bundles
its examples and C/C++ support assets. See the
[Hatchling build configuration](https://hatch.pypa.io/latest/config/build/).
Install `pip install -r requirements.txt -e .` for local development or `pip
install .` for reuse. Rebuild the plugin image after package changes; Docker
installs the package into site-packages. Jobe does not install this package.
Python 3.14.4 (Ubuntu 3.14.4-1ubuntu0.2) and GCC/G++ 15.2.0 were verified
again in the running `PythonCppPlugin-jobe` container on 2026-12-20.
SQL formatting uses sqlparse in the plugin service, with uppercase keywords,
four-space indentation, and preserved comments and literals. Python tests in the
SQL plugin reuse Ruff. Jobe does not install sqlparse and does not need rebuilding
for this addition. Reinstall requirements or rebuild the plugin image to apply it.
Jobe Python 3.14.4 and GCC/G++ 15.2.0 were rechecked from the built image on
2026-10-31; the dated native package snapshots below remain separate from apt pins.
clang-format comes from its binary wheel, so local and container formatting use
the same version. Ace is bundled under `plugins/programming/resources/vendor/ace/1.44.0` and served
locally at `<serviceBase>/static/ace/1.44.0/` by all four plugin scripts. The
standalone dialog loads jQuery from the official jQuery CDN; in LeTTo, jQuery
is supplied by the host application.

Jobe's build and runtime images use Ubuntu 26.04 LTS. Its Python patch version
follows Ubuntu's maintained package rather than Python's newest upstream bugfix
release. Its system Python must be
3.14, checked during the image build. Student submissions use the interpreter
at `/opt/jobe-python/bin/python3`, with NumPy and Pylint selected from the same
requirements file. This virtual environment keeps pip packages separate from
Ubuntu's system packages. The Jobe installer, healthcheck and C/C++ compiler
driver use system Python. Its patch release and other native packages (Apache,
PHP, GCC, Java, Node.js, Octave, Pascal, SQLite and supporting libraries) follow
Ubuntu's repositories, including distribution security fixes; these are not
necessarily the newest upstream versions. Plugin native libraries follow
Debian Trixie. Both plugin Dockerfiles refresh OpenSSL, libssl and zlib from
the distribution repositories during the build. Python 3.14.11 includes the
security fixes from the intervening 3.14 maintenance releases. See the
[Python release](https://www.python.org/downloads/release/python-31411/),
[Debian OpenSSL package](https://packages.debian.org/trixie/openssl) and
[Pillow 13.0.0 security notes](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html#security).

Jobe itself currently tracks its upstream `master` branch through
`JOBE_VERSION`; that is a moving development branch, not a stable release pin.
Its [latest tag, v2.2.2](https://github.com/trampgeek/jobe/tags), predates sandbox
cleanup fixes present in the existing master-based image. This upgrade retains
that branch rather than reverting those fixes to obtain a release tag.

HTTPX2 replaces HTTPX as recommended by the current Starlette test client.
The application keeps the same HTTP client API for registration and readiness
requests. Windows needs the `tzdata` package for `zoneinfo`; Linux images use
the operating system's timezone database.

## Update policy

Jobe installs `libfmt-dev` from Ubuntu for `<fmt/format.h>` and `fmt::format`.
C++ Run and all Catch2 tests link fmt with `-lfmt`, including
C++ teacher tests for C answers. No task-specific flags are required. The image
build compiles and runs a C++17 fmt smoke test. Rebuild and recreate both services
after this addition. On upgrades, check `dpkg-query -W libfmt-dev`, Python and
GCC/G++ in the resulting Jobe image, run the fmt integration tests, and update
this file and the help pages. See the [official fmt documentation](https://fmt.dev/latest/api/).
The rebuilt Jobe image was checked on 2026-10-31: `libfmt-dev`
10.1.1+ds1-4build1, Python 3.14.4 (3.14.4-1ubuntu0.2), and GCC/G++ 15.2.0
(15.2.0-16ubuntu1). These native packages follow Ubuntu updates rather than
exact apt pins.

The teacher-facing [environment help](plugins/programming/resources/help/Environment.html) lists
the verified Jobe interpreter, compiler, installed Python libraries and plugin
tools, with documentation links. It is available from both detailed help pages
at `<serviceBase>/static/help/Environment.html`. When upgrading or rebuilding,
verify the deployed versions and update that page and the version summaries in
`plugins/programming/resources/help/Python.html` and `plugins/programming/resources/help/Cpp.html`. Native versions above
are dated verification snapshots as noted above; they are not apt pins.

Stay on the Python 3.14 minor series and deliberately adopt its newest bugfix
release. An exact Docker tag such as `python:3.14.11-slim-trixie` controls when the
interpreter changes. `python:3.14-slim-trixie` automatically follows bugfix
releases when pulled. Exact tags improve repeatability, but base images and
native package repositories can still change; immutable builds also require
image digests, a transitive dependency lock and package repository snapshots.

Pin direct Python packages to exact versions and update them together after
checking compatibility. pip selects compatible transitive dependencies using
upstream constraints; it does not install prereleases by default. Major updates
need regression checks, especially changes to validation, grading and formatting.

For Windows, install Python 3.14.11 and create a fresh virtual environment:

```powershell
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt -e .
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -m pip list --outdated
```

Select `.venv/Scripts/python.exe` as the IDE interpreter. An existing Python
3.12 environment must be recreated to change its interpreter. On Linux, use
`python3.14 -m venv .venv` and `.venv/bin/python` instead.

For future upgrades, verify release metadata at [PyPI](https://pypi.org/),
[Python](https://www.python.org/downloads/),
[Catch2](https://github.com/catchorg/Catch2/releases),
[Ace](https://github.com/ajaxorg/ace/releases), and
[jQuery](https://blog.jquery.com/). Update the pins and this table, build both
images with `--no-push`, and run the repository tests against the rebuilt plugin
and Jobe. Check the development dialogs after browser-library upgrades.

## LeTTo browser helpers (2026-11-16)

`core/resources/plugins/plugintools.js` starts with the supplied LeTTo helper
snapshot and appends the shared Programming client functions. The upstream
snapshot has no declared version. Its original SHA-256 is
`08d2f0884da11b5059f183e9c2bc041519434d7c254149a71d12ddea3ee1fab9`.
The exact upstream commit and license metadata were not supplied and remain
unverified. The [official LeTTo JavaScript documentation](https://doc.letto.at/wiki/Plugins/JavaScript-Schnittstelle/)
describes obtaining this file from the Java demo plugin (a copy from `letto-plugins`).

Each plugin embeds it before `editor-theme.js` and its language scripts.
`lettoDunkel()` selects the existing Monokai/Chrome Ace themes;
`lettoOnUmgebung()` updates open editors and outputs when the design changes.
Removed plugin roots unsubscribe. Light is the default if LeTTo or the theme
scripts are absent or the environment helpers fail. No browser CDN is required
for these files. Ace and execution runtime versions are unchanged.

The shared REST client in this file handles JSON requests and execution-token
lookup for Python, C++, and SQL. Update the client alongside its Node unit tests
when changing token handling or REST response parsing.

To update the copy, record its source revision/license and checksum, recheck
these two helper APIs and listener cleanup, run the JavaScript unit tests and
resource/registration tests, rebuild the plugin image, and refresh LeTTo's plugin
registration. Keep the shared theme integration separate from the upstream file.
Update the help and version documentation when changing this bundled tool.
Jobe Python 3.14.4 (3.14.4-1ubuntu0.2) and GCC/G++ 15.2.0
(15.2.0-16ubuntu1) were rechecked in the running container on 2026-11-16.


The Programming image uses `plugins/programming/Dockerfile` with the repository
root as the build context. It copies in the LeTTo service code from `core/` and
the application and resources from `plugins/programming/`. The version pins are
listed above. To rebuild both plugin services separately, use
`bash build.sh plugin --no-push` and `bash build.sh circuit --no-push`
(or `build.bat` on Windows).

## Circuit

Circuit runs independently of the Programming and Jobe services. The AMD64
Circuit image was verified on 2026-12-20 with Python 3.14.11 on Debian 13.8
Trixie slim and the security library versions listed above.
Direct Python dependencies are pinned in `plugins/circuit/requirements.txt`.

| Component | Version | Purpose |
| --- | --- | --- |
| [FastAPI](https://fastapi.tiangolo.com/) | 0.168.3 | Shared LeTTo API |
| [Uvicorn](https://www.uvicorn.org/) | 0.58.0 | ASGI server |
| [Pydantic](https://docs.pydantic.dev/) | 2.14.4 | DTO and circuit validation |
| [HTTPX2](https://pypi.org/project/httpx2/) | 2.18.1 | LeTTo Setup registration |
| [NetworkX](https://networkx.org/) | 3.6.1 | Net construction and graph isomorphism |
| [tzdata](https://pypi.org/project/tzdata/) | 2026.6 | Windows development timezone data |
| [JointJS Core](https://www.npmjs.com/package/@joint/core) | 4.3.5 | Bundled SVG editor library, MPL-2.0 |

JointJS is the unmodified browser distribution from npm `@joint/core@4.3.5`.
Corresponding source is available in the
[JointJS v4.3.5 upstream repository](https://github.com/clientIO/joint/tree/7a58cfd4da6b927f6b5729e0d088c50a0f2ef36e).
To upgrade, extract `package/dist/joint.min.js` and `package/LICENSE` from the
versioned npm tarball into `plugins/circuit/resources/plugins/Circuit/vendor/`.
Rename the script to include the new version and update the browser loader,
asset checks and Circuit help. Update the Python pins and the Circuit Dockerfile
for backend or runtime upgrades, then run the Circuit tests and rebuild both
target architectures.
