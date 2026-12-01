"""Fictional source fixture; inspecting these checks does not execute them."""


def convert(source, on_item, *, separator=","):
    rows = tuple(tuple(line.split(separator)) for line in source.splitlines())
    for index, row in enumerate(rows):
        on_item(index, row)
    return len(rows)


def check_callback_rows():
    seen = []
    count = convert("a,b\nc,d", lambda index, row: seen.append((index, row)))
    assert count == 2
    assert seen == [(0, ("a", "b")), (1, ("c", "d"))]
