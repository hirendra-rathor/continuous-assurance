"""Check browser fetch errors and label wrapping in Node with substituted fetch responses."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[3]
CORE_STATIC = REPO_ROOT / "src" / "continuous_assurance" / "_tools" / "visualizers" / "core" / "static"


class SharedBrowserCoreTests(unittest.TestCase):
    def test_fetch_errors_and_overflow_labels(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for shared browser-core tests")

        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            for module in ("api", "strings"):
                (temporary / f"{module}.mjs").write_text(
                    (CORE_STATIC / f"{module}.js").read_text(encoding="utf-8"),
                    encoding="utf-8",
                )

            script = _NODE_REGRESSION_SCRIPT.replace(
                "__API_URI__",
                json.dumps((temporary / "api.mjs").as_uri()),
            ).replace(
                "__STRINGS_URI__",
                json.dumps((temporary / "strings.mjs").as_uri()),
            )
            result = subprocess.run(
                [node, "--input-type=module", "--eval", script],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


_NODE_REGRESSION_SCRIPT = r"""
import assert from "node:assert/strict";
import { fetchJson } from __API_URI__;
import { wrapText } from __STRINGS_URI__;

globalThis.fetch = async () => ({
  ok: false,
  status: 502,
  statusText: "Bad Gateway",
  async json() {
    throw new SyntaxError("HTML is not JSON");
  },
});
await assert.rejects(fetchJson("/unavailable"), /Bad Gateway/);

globalThis.fetch = async () => ({
  ok: false,
  status: 400,
  statusText: "Bad Request",
  async json() {
    return { error: "Invalid request" };
  },
});
await assert.rejects(fetchJson("/invalid"), /Invalid request/);

globalThis.fetch = async () => ({
  ok: true,
  status: 200,
  statusText: "OK",
  async json() {
    return { ok: true };
  },
});
assert.deepEqual(await fetchJson("/ok"), { ok: true });

assert.deepEqual(
  wrapText("123456789 abcdefghij tail", 10, 2),
  ["123456789", "abcd..."],
);
assert.deepEqual(wrapText("short label", 20, 2), ["short label"]);
"""


if __name__ == "__main__":
    unittest.main()
