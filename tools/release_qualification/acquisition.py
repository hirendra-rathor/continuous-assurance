"""Acquire one wheel from its selected index and verify its declared identity."""

from __future__ import annotations

from email import message_from_bytes
import hashlib
from pathlib import Path
import zipfile

from packaging.specifiers import SpecifierSet, InvalidSpecifier
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from .contracts import QualificationError

INDEX_URLS = {
    "pypi": "https://pypi.org/simple/",
    "testpypi": "https://test.pypi.org/simple/",
}


def pip_command(sandbox, *arguments):
    return [
        sandbox.python,
        "-I",
        "-m",
        "pip",
        "--disable-pip-version-check",
        "--no-cache-dir",
        "--no-input",
        *arguments,
        "--retries",
        "1",
        "--timeout",
        "30",
    ]


def download(sandbox, request: dict, *, directory: Path | None = None) -> Path:
    directory = directory or sandbox.root / "artifacts"
    directory.mkdir(parents=True, exist_ok=True)
    sandbox.run(
        "download",
        pip_command(
            sandbox,
            "download",
            "--index-url",
            INDEX_URLS[request["index"]],
            "--no-deps",
            "--only-binary=:all:",
            "--dest",
            directory,
            f"{request['package']}=={request['version']}",
            "--verbose",
        ),
    )
    candidates = list(directory.iterdir())
    if len(candidates) != 1 or candidates[0].suffix != ".whl":
        raise QualificationError(
            "wheel-count", "The download must contain exactly one candidate wheel."
        )
    return candidates[0]


def identify(wheel: Path, request: dict, case: dict, host: dict) -> dict:
    try:
        name, version, _, tags = parse_wheel_filename(wheel.name)
        with zipfile.ZipFile(wheel) as archive:
            metadata = [
                item
                for item in archive.infolist()
                if item.filename.endswith(".dist-info/METADATA")
            ]
            if len(metadata) != 1 or metadata[0].file_size > 2 * 1024 * 1024:
                raise QualificationError(
                    "wheel-metadata", "Expected one bounded wheel METADATA document."
                )
            content = message_from_bytes(archive.read(metadata[0]))
        if (
            canonicalize_name(content.get("Name", "")) != request["package"]
            or Version(content.get("Version", "")) != Version(request["version"])
            or name != request["package"]
            or version != Version(request["version"])
        ):
            raise QualificationError(
                "wheel-identity",
                "Filename and wheel metadata must identify the requested candidate.",
            )
        if not {tag.platform for tag in tags}.intersection(case["wheel_platforms"]):
            raise QualificationError(
                "wheel-platform",
                "Wheel does not match this target's packaged platform claims.",
            )
        requires = content.get("Requires-Python")
        if requires and Version(host["python"]) not in SpecifierSet(requires):
            raise QualificationError(
                "wheel-python",
                f"Candidate requires Python {requires}; observed {host['python']}.",
            )
    except (
        ValueError,
        OSError,
        zipfile.BadZipFile,
        RuntimeError,
        InvalidSpecifier,
    ) as exc:
        if isinstance(exc, QualificationError):
            raise
        raise QualificationError("wheel-metadata", str(exc)) from exc
    with wheel.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    expected = {
        item["filename"]: item["sha256"]
        for item in request.get("expected_artifacts", [])
    }
    if expected and expected.get(wheel.name) != checksum:
        raise QualificationError(
            "publisher-mismatch",
            "Downloaded filename or SHA-256 differs from publishing evidence.",
        )
    return {
        "filename": wheel.name,
        "sha256": checksum,
        "index": request["index"],
        "index_url": INDEX_URLS[request["index"]],
        "publisher_verified": bool(expected),
    }


def install_wheel(sandbox, wheel: Path, sha256: str) -> None:
    """Install only the identified bytes, resolving dependencies from production PyPI."""
    sandbox.run(
        "install",
        pip_command(
            sandbox,
            "install",
            "--index-url",
            INDEX_URLS["pypi"],
            "--report",
            sandbox.root / "pip-install.json",
            wheel.as_uri() + "#sha256=" + sha256,
        ),
    )
