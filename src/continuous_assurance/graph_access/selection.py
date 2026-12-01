"""Enumerate bounded corpus candidates with shared selection and scope evidence."""


def selected_nodes(index, selection, work):
    scopes = index.selected_scopes(selection)
    work.scopes.update(scopes & index.available)
    work.unavailable.update(scopes - index.available)
    for identity in index.selection_candidates(selection):
        if not work.spend():
            return
        if (not index.owners.get(identity) or
                (identity not in index.visible and any(p not in index.availability for p in index.owners[identity]))):
            if index.unclassified_matches(identity, selection):
                work.admit(identity)
            continue
        if index.matches(identity, selection):
            yield identity
