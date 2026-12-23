# Repository instructions

## GitHub and Docker publishing

Use GitHub solely for source code management. Do not add GitHub Actions
workflows or configure automated builds, tests, or publishing on GitHub.
Run checks locally when needed. The repository owner builds Docker images and
publishes them to Docker Hub from the local development computer using the
existing build scripts.

## Browser tests

Browser tests may be used temporarily during development to verify UI changes.
Do not keep or commit browser tests, browser-specific fixtures, or browser test
instructions in the finished version. Remove temporary browser tests before
preparing changes for commit, and preserve any browser-test removals made by the
user. Keep appropriate non-browser unit and integration tests instead.

## Dependency changes

Whenever changing dependencies, runtime or compiler versions, Docker base images,
or bundled tools/libraries (including `requirements.txt`, either Dockerfile,
Catch2, Ace, or jQuery), remind the user to update the help and version
documentation. Include this reminder in the final response and state whether
the relevant documentation was updated or what remains to be verified.

Update the relevant documentation as part of the dependency change:

- `DEPENDENCIES.md`: versions, runtime details, and upgrade instructions.
- `plugins/programming/resources/help/Environment.html`: exact verified runtime/compiler versions,
  installed libraries, tools, and official documentation links, grouped by
  Python and C/C++.
- `plugins/programming/resources/help/Python.html` and `plugins/programming/resources/help/Cpp.html`: affected version
  summaries and configuration guidance. Keep the environment section at the end.
- `plugins/programming/resources/formatting/README.md` and `README.md`: affected tool/runtime details.

Verify Jobe Python and GCC/G++ versions from the built or running Jobe image;
do not infer exact native package versions from a Docker base tag. Date verified
version snapshots. If verification is unavailable, clearly identify the pending
check instead of presenting an assumed version as verified.
