"""Select Design Explorer warnings for historically qualified models."""

STALE_CODES = frozenset({
    "lifecycle.qualification-stale", "lifecycle.branch-mismatch",
    "corpus.source-revision-invalid", "corpus.source-dirty",
    "corpus.source-changed", "corpus.source-unavailable",
    "corpus.source-index-flags", "corpus.source-line-endings", "corpus.source-transformation",
})


def stale_warning(reason):
    """Allow historical browsing only for source, storage, or resource drift."""
    if reason.code not in STALE_CODES:
        return None
    return {
        "code": "design-explorer.qualification-stale", "severity": "warning", "owner": "corpus",
        "message": ("The preserved model still matches its recorded passing validation. "
                    "That validation does not qualify the current source checkout, application resources, "
                    "or model storage. Source evidence may have moved or disappeared. "
                    f"{reason.code}: {reason}"),
    }
