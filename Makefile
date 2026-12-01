.DEFAULT_GOAL := plugin

.PHONY: plugin

# See docs/testing-plugin.md for local installation in Codex and Claude Code.
plugin:
	python3 scripts/build_plugin.py

PYTHON ?= uv run --locked python
PYTEST ?= uv run --locked pytest
# Use separate processes for CPU-heavy checks; zero keeps debugging in-process.
PYTEST_WORKERS ?= 4
PYTEST_PARALLEL_ARGS = $(if $(strip $(PYTEST_WORKERS)),-n $(PYTEST_WORKERS) --dist=worksteal)
PYTEST_ARGS ?=
OPA ?= opa
export OPA
# Use this trusted development checkout's locked renderer for validation.
MMDC ?= $(CURDIR)/node_modules/.bin/mmdc
export MMDC

RETAINED_SCHEMA_ROOTS = --schema-root contracts/continuous-assurance --schema-root contracts/agent-tools --schema-root contracts/cli --schema-root contracts/release-qualification

.PHONY: validate-pre-commit validate-pre-pr validate-pr validate-main validate-ci
# Checkpoints reject PYTEST_ARGS filters; use an explicit component or make test
# for investigation. Plan inspection never executes validation.
PLAN ?= 0
COVERAGE ?= 0
TEST_SHARD ?=
TEST_LANE ?=
BASE ?=
export PYTEST_ARGS PYTEST_WORKERS COVERAGE TEST_SHARD TEST_LANE
# Inspection and comparison overrides must be explicit on this Make invocation.
# Quote the base as one shell argument, preserving embedded apostrophes.
BASE_FROM_COMMAND_LINE := $(filter command line,$(origin BASE))
override BASE := $(value BASE)
VALIDATION_OPTIONS = $(if $(filter command line,$(origin PLAN)),$(if $(filter 1,$(PLAN)),--plan)) $(if $(BASE_FROM_COMMAND_LINE),$(if $(strip $(BASE)),--base '$(subst ','"'"',$(BASE))'))

validate-pre-commit validate-pre-pr validate-pr validate-main:
	$(PYTHON) -m tools.testing --stage $(patsubst validate-%,%,$@) $(VALIDATION_OPTIONS)

validate-ci:
	$(PYTHON) -m tools.testing --stage main --coverage $(VALIDATION_OPTIONS)

.PHONY: validate-lint validate-types validate-ruff-probe
validate-lint:
	$(PYTHON) -m ruff check src/continuous_assurance apps/agent-tools/src/agent_tools apps/design-explorer/src/continuous_assurance_design_explorer apps/corpus-mcp/src/corpus_mcp tools/release_qualification tools/version_inventory.py tools/testpypi.py

validate-types:
	$(PYTHON) -m mypy --config-file pyproject.toml

validate-ruff-probe:
	$(PYTHON) -m pytest -o 'addopts=-q --strict-markers' 'tests/integration/validation/test_validation_lifecycle.py::test_configured_static_tools_reject_invalid_code[ruff]'

.PHONY: build-wheel runtime-install runtime-install-local
# Pass paths literally through the environment, including spaces and dollars.
# Defaults live in the operator helper; bootstrap without the checkout's .venv.
override CA_RUNTIME := $(value CA_RUNTIME)
override CA_PYTHON_VERSION := $(value CA_PYTHON_VERSION)
override WHEEL := $(value WHEEL)
override WHEEL_DIR := $(value WHEEL_DIR)
override CA_ASSISTANT := $(value CA_ASSISTANT)
override CA_PROFILE_ROOT := $(value CA_PROFILE_ROOT)
export CA_RUNTIME CA_PYTHON_VERSION CA_ASSISTANT CA_PROFILE_ROOT WHEEL WHEEL_DIR
build-wheel runtime-install runtime-install-local:
	uv run --no-project --python '>=3.11' python -m tools.runtime_install $@

.PHONY: skill-install-design-proposal skill-install-trace-modeling skill-install-explore-design validate-skills
# Export the literal override; do not interpolate install paths into shell code.
ifneq ($(origin CODEX_SKILLS_INSTALL_ROOT),undefined)
override CODEX_SKILLS_INSTALL_ROOT := $(value CODEX_SKILLS_INSTALL_ROOT)
export CODEX_SKILLS_INSTALL_ROOT
endif
skill-install-design-proposal skill-install-trace-modeling skill-install-explore-design:
	$(PYTHON) -m tools.skill_packages install $(patsubst skill-install-%,%,$@)

validate-skills:
	$(PYTHON) -m tools.testing --stage component --component skills $(VALIDATION_OPTIONS)

.PHONY: validate-routine validate-sequential
validate-routine validate-sequential:
	$(PYTHON) -m tools.testing --stage $(patsubst validate-%,%,$@) $(VALIDATION_OPTIONS)

.PHONY: test
test:
	$(PYTEST) $(PYTEST_PARALLEL_ARGS) $(PYTEST_ARGS)

.PHONY: validate-agent-tools validate-contract validate-authoring validate-compilation validate-integrity validate-graph-access validate-corpus-lenses validate-corpus
validate-agent-tools:
	$(PYTHON) -m tools.testing --stage component --component agent-tools $(VALIDATION_OPTIONS)
validate-contract:
	$(PYTHON) -m tools.testing --stage component --component schemas --component areas --component compiler --component integrity $(VALIDATION_OPTIONS)
validate-authoring:
	$(PYTHON) -m tools.testing --stage component --component sources --component markdown --component corpus-cli $(VALIDATION_OPTIONS)
validate-compilation:
	$(PYTHON) -m tools.testing --stage component --component compiler $(VALIDATION_OPTIONS)
validate-integrity:
	$(PYTHON) -m tools.testing --stage component --component integrity $(VALIDATION_OPTIONS)
validate-graph-access:
	$(PYTHON) -m tools.testing --stage component --component graph-access $(VALIDATION_OPTIONS)
validate-corpus-lenses:
	$(PYTHON) -m tools.testing --stage component --component lenses $(VALIDATION_OPTIONS)
validate-corpus:
	$(PYTHON) -m tools.testing --stage component --component corpus-cli $(VALIDATION_OPTIONS)

.PHONY: validate-schemas
validate-schemas:
	$(PYTHON) -m tools.validate_schemas $(RETAINED_SCHEMA_ROOTS)

.PHONY: validate-visualizers
validate-visualizers:
	$(PYTHON) -m tools.testing --stage component --component visualizers $(VALIDATION_OPTIONS)

.PHONY: validate-corpus-mcp validate-corpus-mcp-integration

validate-corpus-mcp:
	$(PYTHON) -m tools.testing --stage component --component corpus-mcp --component runtime $(VALIDATION_OPTIONS)

validate-corpus-mcp-integration:
	$(PYTEST) $(sort $(wildcard apps/corpus-mcp/tests/*_smoke.py)) $(PYTEST_ARGS)

.PHONY: validate-design-explorer
validate-design-explorer:
	$(PYTHON) -m tools.testing --stage component --component design-explorer $(VALIDATION_OPTIONS)

.PHONY: validate-design-explorer-frontend
validate-design-explorer-frontend:
	node --test apps/design-explorer/tests/design_explorer_corpus_frontend.test.mjs apps/design-explorer/tests/reading_outline_frontend.test.mjs apps/design-explorer/tests/semantic_area_frontend.test.mjs apps/design-explorer/tests/area_reader_state.test.mjs apps/design-explorer/tests/system_map_frontend.test.mjs
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/shell/theme-shell.js
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/shell/semantic-area.js
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/shell/area-graphs.js
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/shell/area-reader.js
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/app.mjs
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/routing.mjs
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/views/reading.mjs
	node --check apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/views/connections.mjs

.PHONY: validate-design-explorer-browser
validate-design-explorer-browser:
	$(PYTEST) $(sort $(wildcard apps/design-explorer/tests/*_browser_smoke.py)) $(PYTEST_ARGS)

.PHONY: validate-mermaid-render
validate-mermaid-render:
	$(PYTEST) tests/integration/visualizers/mermaid_render_smoke.py $(PYTEST_ARGS)

.PHONY: validate-versions
validate-versions:
	$(PYTHON) -m tools.version_inventory --check
