"""Check acquired-wheel identity at component scope with tiny zip fixtures.

Real metadata and filenames exercise candidate, platform, Python and publisher
rejections. HTTP acquisition and installation belong to the integration suite.
"""

import hashlib
from pathlib import Path
from zipfile import ZipFile

import pytest

from tools.release_qualification.acquisition import identify, download
from tools.release_qualification.contracts import QualificationError


def candidate(
    tmp_path,
    *,
    name="continuous-assurance",
    version="1.0rc1",
    python=">=3.11",
    metadata_name=None,
    metadata_version=None,
    platform="manylinux_2_17_x86_64",
):
    path = tmp_path / f"{name.replace('-', '_')}-{version}-py3-none-{platform}.whl"
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "candidate.dist-info/METADATA",
            f"Name: {metadata_name or name}\nVersion: {metadata_version or version}\nRequires-Python: {python}\n",
        )
    return path


def inputs():
    return (
        {"package": "continuous-assurance", "version": "1.0rc1", "index": "testpypi"},
        {"wheel_platforms": ["manylinux_2_17_x86_64"]},
        {"python": "3.11.9"},
    )


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"name": "other"}, "wheel-identity"),
        ({"version": "2.0"}, "wheel-identity"),
        ({"metadata_name": "other"}, "wheel-identity"),
        ({"metadata_version": "2.0"}, "wheel-identity"),
        ({"platform": "any"}, "wheel-platform"),
        ({"python": ">=3.12"}, "wheel-python"),
        ({"python": "not-python"}, "wheel-metadata"),
    ],
)
def test_candidate_metadata_must_match_the_requested_release_and_case(
    tmp_path, changes, code
):
    with pytest.raises(QualificationError, match=code):
        identify(candidate(tmp_path, **changes), *inputs())


@pytest.mark.parametrize("fault", ["corrupt", "missing", "duplicate", "oversized"])
def test_unusable_metadata_is_rejected_before_installation(tmp_path, fault):
    path = candidate(tmp_path)
    if fault == "corrupt":
        path.write_bytes(b"not a wheel")
    else:
        with ZipFile(path, "w") as archive:
            if fault == "duplicate":
                archive.writestr("one.dist-info/METADATA", "Name: continuous-assurance")
                archive.writestr("two.dist-info/METADATA", "Name: continuous-assurance")
            if fault == "oversized":
                archive.writestr("one.dist-info/METADATA", b"x" * (2 * 1024 * 1024 + 1))
    with pytest.raises(QualificationError, match="wheel-metadata"):
        identify(path, *inputs())


def test_publisher_manifest_is_optional_but_binding_when_supplied(tmp_path):
    path = candidate(tmp_path)
    request, case, host = inputs()
    result = identify(path, request, case, host)
    assert result["publisher_verified"] is False
    assert result["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    request["expected_artifacts"] = [
        {"filename": path.name, "sha256": result["sha256"]}
    ]
    assert identify(path, request, case, host)["publisher_verified"] is True
    request["expected_artifacts"][0]["filename"] = "another.whl"
    with pytest.raises(QualificationError, match="publisher-mismatch"):
        identify(path, request, case, host)


@pytest.mark.parametrize("files", [[], ["one.whl", "two.whl"], ["source.tar.gz"]])
def test_acquisition_rejects_ambiguous_or_nonwheel_download_output(tmp_path, files):
    class DownloadProcess:
        root = tmp_path
        python = Path("/python")

        def run(self, *arguments):
            pass

    output = tmp_path / "artifacts"
    output.mkdir()
    for file in files:
        (output / file).touch()
    with pytest.raises(QualificationError, match="wheel-count"):
        download(DownloadProcess(), inputs()[0])
