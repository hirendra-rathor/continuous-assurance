"""Render the four public skill examples from the MCP plugin's editable SVGs."""

import hashlib
from pathlib import Path
import subprocess
import zlib


def render(source, target):
    svg = source.read_bytes()
    png = subprocess.check_output(["rsvg-convert", "--zoom=2"], input=svg)
    # A standard PNG text chunk identifies the source without requiring a renderer in CI.
    text = b"Source-SHA256\0" + hashlib.sha256(svg).hexdigest().encode("ascii")
    chunk = b"tEXt" + text
    source_record = len(text).to_bytes(4, "big") + chunk + zlib.crc32(chunk).to_bytes(4, "big")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(png[:-12] + source_record + png[-12:])  # Keep IEND last.


if __name__ == "__main__":
    plugins = Path(__file__).resolve().parents[1] / "plugins"
    for skill in ("design-proposal", "explore-design"):
        assets = Path("skills", skill, "assets")
        for diagram in ("expanded-summary", "collaboration"):
            source = plugins / "continuous-assurance-mcp" / assets / f"{diagram}.svg"
            target = plugins / "continuous-assurance" / assets / f"{diagram}.png"
            render(source, target)
