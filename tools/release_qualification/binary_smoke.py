"""Qualify the candidate's packaged OPA identity and a bounded native evaluation."""

import json

from .package_smoke import require

OPA_CHECKS = {
    "opa-identity": "The production selector returns the wheel's native binary with its manifest SHA-256.",
    "opa-version": "The bundled executable reports the candidate manifest's OPA version and Rego v1.",
    "opa-evaluation": "The bundled executable evaluates a local Rego v1 rule with input 41 and returns 42.",
}


def binary_checks(checker, case):
    def identity():
        observed = checker.observe("opa-identity", checker.probe("opa-identity", "--target", case["target"]))
        require(observed["sha256"] == observed["expected_sha256"], "smoke-opa-hash",
                "Bundled OPA bytes do not match the candidate manifest's native target.")
        return observed

    binary = checker.check("opa-identity", identity)
    if binary is None:
        return

    def version():
        output = checker.sandbox.run("smoke-opa-version", [binary["path"], "version"])
        observed = checker.observe("opa-version", {"output": output, "expected_version": binary["version"]})
        lines = output.splitlines()
        observed["version"] = next((line.removeprefix("Version: ") for line in lines if line.startswith("Version: ")), None)
        observed["rego_version"] = next((line.removeprefix("Rego Version: ") for line in lines if line.startswith("Rego Version: ")), None)
        require(f"Version: {binary['version']}" in lines and "Rego Version: v1" in lines,
                "smoke-opa-version", "Bundled OPA does not report the required version and Rego v1.")
        return observed

    if checker.check("opa-version", version) is None:
        return

    def evaluation():
        policy = checker.sandbox.cwd / "qualification-smoke.rego"
        inputs = checker.sandbox.cwd / "qualification-smoke.json"
        policy.write_text("package qualification_smoke\nimport rego.v1\nanswer := input.value + 1\n", encoding="utf-8")
        inputs.write_text('{"value": 41}\n', encoding="utf-8")
        observed = checker.observe("opa-evaluation", {"input": {"value": 41}, "expected_value": 42})
        observed["output"] = checker.sandbox.run("smoke-opa-evaluation", [
            binary["path"], "eval", "--format=json", "--fail", "--data", policy,
            "--input", inputs, "data.qualification_smoke.answer"])
        result = json.loads(observed["output"])
        observed["result"] = result
        del observed["output"]
        require(isinstance(result, dict), "smoke-opa-result", "OPA result is not a JSON object.")
        entries = result.get("result", [])
        require(isinstance(entries, list) and len(entries) == 1 and isinstance(entries[0], dict),
                "smoke-opa-result", "OPA did not return exactly one evaluation result.")
        expressions = entries[0].get("expressions", [])
        require(isinstance(expressions, list) and len(expressions) == 1 and isinstance(expressions[0], dict),
                "smoke-opa-result", "OPA did not return exactly one expression.")
        value = expressions[0].get("value")
        observed["value"] = value
        require(not result.get("errors") and type(value) is int and value == 42,
                "smoke-opa-result", "OPA did not return the single expected integer value 42.")
        return observed

    checker.check("opa-evaluation", evaluation)
