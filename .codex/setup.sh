#!/usr/bin/env bash

set -euo pipefail

readonly script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly repo_root="$(cd -- "${script_dir}/.." && pwd)"
readonly runtime_dir="${CODEX_CLOUD_RUNTIME_DIR:-${repo_root}/.codex-runtime}"
readonly runtime_bin="${runtime_dir}/bin"

usage() {
  cat <<'EOF'
Usage: .codex/setup.sh [--check]

Without arguments, install the locked Python and Node development dependencies
and pinned OPA, then prepare tool paths for one validation shell. With --check, verify prerequisites including OPA without installing.
EOF
}

fail() {
  printf 'Codex cloud setup: %s\n' "$*" >&2
  exit 1
}

require_command() {
  local command_name="$1"
  command -v "${command_name}" >/dev/null 2>&1 ||
    fail "${command_name} is required but was not found"
}

check_node_version() {
  node -e 'const [major, minor] = process.versions.node.split(".").map(Number);
    process.exit(Number(major < 22 || (major === 22 && minor < 13)))' ||
    fail "Node.js 22.13 or newer is required; found $(node --version)"
}

check_prerequisites() {
  require_command git
  require_command make
  require_command node
  require_command npm
  require_command uv
  check_node_version

  [[ -f "${repo_root}/pyproject.toml" ]] || fail "pyproject.toml is missing"
  [[ -f "${repo_root}/uv.lock" ]] || fail "uv.lock is missing"
  [[ -f "${repo_root}/package.json" ]] || fail "package.json is missing"
  [[ -f "${repo_root}/package-lock.json" ]] || fail "package-lock.json is missing"
}

check_opa() {
  local executable="$1" version major minor
  [[ -x "${executable}" ]] || fail "OPA is unavailable; run .codex/setup.sh or set OPA=/path/to/opa"
  version="$("${executable}" version)" || fail "could not determine the OPA version"
  [[ "${version}" =~ Version:\ ([0-9]+)\.([0-9]+)\.[0-9]+ ]] || fail "OPA returned an invalid version"
  major="${BASH_REMATCH[1]}"
  minor="${BASH_REMATCH[2]}"
  ((major > 1 || (major == 1 && minor >= 8))) || fail "OPA 1.8 or newer is required"
  [[ "${version}" == *"Rego Version: v1"* ]] || fail "OPA must default to Rego v1"
}

opa_digest_matches() {
  node -e '
    const fs = require("node:fs"), crypto = require("node:crypto");
    const [path, expected] = process.argv.slice(1);
    const actual = crypto.createHash("sha256").update(fs.readFileSync(path)).digest("hex");
    process.exit(actual === expected ? 0 : 1);
  ' "$1" "$2"
}

prepare_opa() {
  local asset digest download executable
  if [[ -n "${OPA:-}" && "${OPA}" != "${runtime_bin}/opa" ]]; then
    executable="$(command -v -- "${OPA}")" || fail "OPA override is unavailable: ${OPA}"
  elif [[ "${mode}" == "check" ]]; then
    executable="${runtime_bin}/opa"
    if [[ ! -x "${executable}" ]]; then
      executable="$(command -v opa || true)"
    fi
  else
    # Pin both version and release-asset digest so cached setup is reproducible.
    local target pin version
    target="$(uname -s)-$(uname -m)"
    [[ "${target}" != Linux-arm64 ]] || target=Linux-aarch64
    if pin="$(node -e '
      const release = require(process.argv[1]), target = release.targets[process.argv[2]];
      if (!target) process.exit(2);
      console.log(release.version, target.asset, target.sha256);
    ' "${repo_root}/distribution/opa/release.json" "${target}")"; then
      :
    else
      local status=$?
      if [[ "${status}" == 2 ]]; then
        fail "unsupported OPA platform; set OPA to an installed OPA 1.8+ executable"
      fi
      fail "Cannot read OPA release manifest at ${repo_root}/distribution/opa/release.json; restore it from the repository"
    fi
    read -r version asset digest <<< "${pin}"
    executable="${runtime_bin}/opa"
    mkdir -p -- "${runtime_bin}"
    if [[ ! -x "${executable}" ]] || ! opa_digest_matches "${executable}" "${digest}"; then
      require_command curl
      download="$(mktemp "${runtime_bin}/.opa-download.XXXXXX")"
      printf 'Installing OPA %s (%s)...\n' "${version}" "${asset}"
      if ! curl --fail --location --silent --show-error \
        "https://github.com/open-policy-agent/opa/releases/download/v${version}/${asset}" \
        --output "${download}" || ! opa_digest_matches "${download}" "${digest}"; then
        rm -f -- "${download}"
        fail "OPA download failed or its SHA-256 digest did not match the pinned release"
      fi
      chmod 0755 "${download}"
      mv -f -- "${download}" "${executable}"
    fi
  fi
  check_opa "${executable}"
  export OPA="$(cd -- "$(dirname -- "${executable}")" && pwd)/$(basename -- "${executable}")"
}

puppeteer_browser() {
  node --input-type=module --eval '
    import { createRequire } from "node:module";
    import { join } from "node:path";
    const require = createRequire(
      join(process.cwd(), "node_modules/@mermaid-js/mermaid-cli/src/cli.js")
    );
    const puppeteer = require("puppeteer");
    process.stdout.write(await puppeteer.executablePath());
  '
}

mode="setup"
if (($# > 1)); then
  usage >&2
  exit 2
fi
if (($# == 1)); then
  case "$1" in
    --check)
      mode="check"
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
fi

check_prerequisites
[[ "${runtime_dir}" == /* ]] || fail "Choose an absolute CODEX_CLOUD_RUNTIME_DIR."
prepare_opa
if [[ "${mode}" == "check" ]]; then
  printf 'Codex cloud prerequisites are available.\n'
  exit 0
fi

cd -- "${repo_root}"
export PUPPETEER_CACHE_DIR="${PUPPETEER_CACHE_DIR:-${runtime_dir}/puppeteer}"
export UV_CACHE_DIR="${UV_CACHE_DIR:-${runtime_dir}/uv-cache}"

printf 'Synchronizing locked Python dependencies with uv...\n'
uv sync --locked --all-groups

browser="${PUPPETEER_EXECUTABLE_PATH:-}"
# Earlier setup-script revisions persisted their managed browser path. Ignore
# that legacy value so maintenance reselects the build owned by the current
# lockfile instead of carrying an old Puppeteer revision forward.
if [[ "${browser}" == "${runtime_dir}/puppeteer/"* ]]; then
  browser=""
  unset PUPPETEER_EXECUTABLE_PATH
fi
if [[ -n "${browser}" ]]; then
  [[ -x "${browser}" ]] ||
    fail "PUPPETEER_EXECUTABLE_PATH is not executable: ${browser}"
  browser="$(cd -- "$(dirname -- "${browser}")" && pwd)/$(basename -- "${browser}")"
  export PUPPETEER_SKIP_DOWNLOAD=true
else
  unset PUPPETEER_SKIP_DOWNLOAD
fi

printf 'Installing locked Node development tools...\n'
npm ci --no-audit --no-fund

mkdir -p -- "${runtime_bin}"
if [[ -z "${browser}" ]]; then
  browser="$(puppeteer_browser)" ||
    fail "could not locate the Chromium executable installed by Puppeteer"
fi
[[ -x "${browser}" ]] ||
  fail "Chromium browser is not executable: ${browser}"
export PUPPETEER_EXECUTABLE_PATH="${browser}"

# Desktop browser journeys need hover and a fine pointer on headless hosts.
wrapper="$(mktemp "${runtime_bin}/.chromium.XXXXXX")"
{
  printf '%s\n' '#!/usr/bin/env bash' \
    'if [[ "${CI:-}" == true && "${CA_CI_DISABLE_CHROMIUM_SANDBOX:-}" == 1 ]]; then' \
    '  set -- --no-sandbox --disable-setuid-sandbox "$@"' 'fi'
  printf 'exec %q --blink-settings=availableHoverTypes=2,primaryHoverType=2,availablePointerTypes=4,primaryPointerType=4 "$@"\n' "${browser}"
} >"${wrapper}"
chmod 0755 "${wrapper}"
mv -f -- "${wrapper}" "${runtime_bin}/chromium"

export DESIGN_EXPLORER_CHROME="${runtime_bin}/chromium"
export MMDC="${repo_root}/node_modules/.bin/mmdc"
# A caller can source these quoted values for a single validation command.
environment="$(mktemp "${runtime_dir}/.environment.XXXXXX")"
for name in OPA MMDC DESIGN_EXPLORER_CHROME PUPPETEER_EXECUTABLE_PATH PUPPETEER_CACHE_DIR UV_CACHE_DIR; do
  printf 'export %s=%q\n' "${name}" "${!name}"
done >"${environment}"
mv -f -- "${environment}" "${runtime_dir}/environment.sh"

uv run --locked python -c \
  'import continuous_assurance, jsonschema, markdown_it, pytest, referencing, yaml; print("Python environment ready")'
"${MMDC}" --version
printf 'Chromium executable ready: %s\n' "${browser}"

printf 'Prepared tool paths in %s/environment.sh\n' "${runtime_dir}"
