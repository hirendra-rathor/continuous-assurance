"""Source path safety and the exchange grammar accept the same file names."""

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.repository_files import InputError, checked_path


pytestmark = [pytest.mark.contract, pytest.mark.checkpoint_baseline]


@pytest.mark.parametrize(
    "path,accepted",
    [
        ("docs/main.md", True),
        ("docs/My Notes.md", True),
        ("docs/análisis.md", True),
        ("設計/🙂.md", True),
        (".drafts/example.md", True),
        ("", False),
        ("/outside.md", False),
        ("C:/outside.md", False),
        ("C:outside.md", False),
        ("../outside.md", False),
        ("docs/../outside.md", False),
        ("./main.md", False),
        ("docs/.", False),
        ("docs/..", False),
        ("docs//main.md", False),
        ("docs/", False),
        ("docs\\main.md", False),
        ("docs/line\nbreak.md", False),
        ("docs/zero\0.md", False),
        ("docs/\x7f.md", False),
        ("docs/\udcff.md", False),
    ],
)
def test_loader_and_exchange_path_rules_agree(tooling_root, path, accepted):
    errors = validate_payload(
        tooling_root, "corpus-common", path, definition="relativePath"
    )
    if accepted:
        assert checked_path(path) == path
        assert errors == []
    else:
        with pytest.raises(InputError) as error:
            checked_path(path)
        assert error.value.code == "corpus.input-path-invalid"
        assert repr(path) in str(error.value)
        assert errors and {item["code"] for item in errors} == {"corpus.schema-invalid"}
