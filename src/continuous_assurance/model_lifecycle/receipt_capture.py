"""Capture portable file identities, bytes, and symlink evidence for lifecycle receipts."""

from hashlib import sha256
from pathlib import Path

from ..corpus_sources.filesystem import FilesystemSources
from ..diagnostics import canonical_json
from ..repository_files import InputError
from ..source_capture import SourceCapture
from ..source_models import CapturedFile, FileSelection
from ..source_layouts.tree import ignored_basename


def digest_captures(captures):
    digest = sha256()
    for item in sorted(captures, key=lambda item: item.source):
        digest.update(canonical_json([item.source.binding(), sorted(item.roles), len(item.content)]).encode())
        digest.update(item.content)
    return digest.hexdigest()


def tree_captures(root, identity, path=".", *, suffix=None, budget=None, ignore_basenames=(".git", ".DS_Store", "._*", ".#*", "__pycache__")):
    """Reuse source capture's containment and link evidence, including non-Markdown members."""
    reader = FilesystemSources(identity, root, budget=budget)
    capture = SourceCapture({identity: reader}, budget=reader.budget)
    pending = [path]
    try:
        while pending:
            parent = pending.pop()
            for name in reader.directory_entries(parent):
                if ignored_basename(name, ignore_basenames):
                    continue
                relative = name if parent == "." else parent + "/" + name
                _, kind, linked = reader.entry_info(relative)
                if kind == "directory":
                    if linked:
                        raise InputError("lifecycle.capture-incomplete", f"Directory link cannot supply a checkpoint: {relative}")
                    pending.append(relative)
                elif kind == "file" and (suffix is None or Path(name).suffix == suffix):
                    capture.capture(FileSelection(identity, relative), "receipt")
                elif kind != "file":
                    raise InputError("lifecycle.capture-incomplete", f"Nonregular candidate member: {relative}")
    except (InputError, OSError) as exc:
        raise InputError("lifecycle.capture-incomplete", f"Cannot complete receipt capture: {exc}") from exc
    if capture.diagnostics:
        raise InputError("lifecycle.capture-incomplete", str(capture.diagnostics))
    return [CapturedFile(source, content, frozenset(roles))
            for source, (content, roles) in capture.captures.items()]


def capture_member(reader, path):
    """Capture one explicitly selected file with its resolved path and link evidence."""
    capture = SourceCapture({reader.identity: reader}, budget=reader.budget)
    capture.capture(FileSelection(reader.identity, path), "receipt")
    if capture.diagnostics:
        raise InputError("lifecycle.capture-incomplete", str(capture.diagnostics))
    return capture.files
