#!/usr/bin/env bash
# Install a built Unix wheel and validate a fixture with only its bundled OPA.
set -euo pipefail

target=${1:?pass the wheel target}
wheel_dir=${2:?pass the directory containing the wheel}
fixture="$PWD/modelers/compact/qualification/fixtures/parcel-desk"
python="$RUNNER_TEMP/ca-wheel/bin/python"
uv export --locked --no-dev --no-emit-project --output-file "$RUNNER_TEMP/runtime.txt" > /dev/null
uv venv "$RUNNER_TEMP/ca-wheel" --python 3.11
options=(--only-binary :all:)
if [[ "$target" == Darwin-x86_64 ]]; then
  # The Intel macOS cryptography sdist needs the locked tools and Homebrew OpenSSL.
  uv export --locked --no-dev --no-emit-project --no-emit-package cryptography --output-file "$RUNNER_TEMP/bootstrap.txt" > /dev/null
  uv pip install --python "$python" --require-hashes --only-binary :all: --no-deps -r "$RUNNER_TEMP/bootstrap.txt" -r distribution/macos-intel-build.txt
  OPENSSL_DIR="$(brew --prefix openssl@3)"
  export OPENSSL_DIR
  options=(--no-build-isolation)
fi
uv pip install --python "$python" --require-hashes "${options[@]}" -r "$RUNNER_TEMP/runtime.txt"
uv pip install --python "$python" --no-deps "$wheel_dir"/*.whl
uv pip check --python "$python"

cd "$RUNNER_TEMP"
unset OPA
export PATH="$RUNNER_TEMP/ca-wheel/bin"
if command -v opa; then exit 1; fi
python -I -m continuous_assurance validate-model --corpus-root "$fixture" --repository-id repo:fixture --format json > report.json
python -I -c 'import json; r = json.load(open("report.json")); assert (r["outcome"], r["coverage"], r["diagnostics"]) == ("pass", "complete", [])'
