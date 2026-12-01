"""Lexical matcher units verify Unicode equivalence, original offsets, and work bounds.

These tests use strings and synthetic work counters, including a Unicode-only
reference path for the ASCII optimization. Graph scope and retained capture
fidelity belong to the search and compiler integration suites.
"""

import random
from types import SimpleNamespace
from unicodedata import normalize

import pytest

from continuous_assurance.graph_access.lexical import CHUNK_SIZE, _CanonicalText, first_match, normalize_phrase
from continuous_assurance.graph_access import lexical
from continuous_assurance.graph_access.traversal import QueryWork


def match(text, phrase, budget=100):
    work = QueryWork(budget, SimpleNamespace())
    return first_match(text, 0, len(text), normalize_phrase(phrase), work), work


@pytest.mark.parametrize("text,phrase,offset", [
    ("No ADMISSION until approved", "admission", 3),
    ("The Cafe\u0301 is open", "CAFÉ", 4),
    ("The Straße", "STRASSE", 4),
    ("prefix ß suffix", "s suffix", 7),
    (" A\t\r\nqueued\u00a0 batch \n", " QUEUED   BATCH ", 5),
    ("no [x].* interpretation", "[x].*", 3),
    ("prefix \u1100\u1161\u11a8 end", "각", 7),
    ("\u0301\u0323x", "\u0323\u0301", 0),
    ("a\u0315\u0300!", "à\u0315", 0),
    ("admission", "admissions", None),
    ("sealed bag", "bag sealed", None),
    ("ababababac", "ababac", 4),
])
def test_matching_maps_normalized_phrases_to_original_characters(text, phrase, offset):
    actual, work = match(text, phrase)
    assert actual == offset
    assert work.used == 1 and not work.reasons


@pytest.mark.parametrize("boundary", ["queued\r\n batch", "Cafe\u0301", "Straße", "\u1100\u1161\u11a8"])
def test_normalization_and_phrases_cross_chunks(boundary):
    text = "x" * (CHUNK_SIZE - 2) + boundary + " after"
    actual, work = match(text, normalize_phrase(boundary))
    assert actual == CHUNK_SIZE - 2
    assert work.used == 2 and not work.reasons
    cutoff, work = match(text, normalize_phrase(boundary), budget=1)
    assert cutoff is None and work.reasons == {"max-work"}


def test_work_cutoff_does_not_finalize_a_combining_sequence_or_read_the_tail():
    text = "x" * (CHUNK_SIZE - 1) + "e\u0301 rest"
    assert match(text, "e", budget=1)[0] is None
    assert match(text, "e")[0] == CHUNK_SIZE + 3  # The e in rest, never the accented e.
    long_marks = "a" + "\u0315" * (CHUNK_SIZE * 2) + "\u0300"
    actual, work = match(long_marks, "à", budget=1)
    assert actual is None and work.used == 1 and work.reasons == {"max-work"}


def test_matching_observes_only_the_requested_extent_and_can_stop_early():
    text = "outside target\nTARGET inside\noutside target"
    work = QueryWork(1, SimpleNamespace())
    assert first_match(text, 15, 28, "target", work) == 0
    assert work.used == 1 and not work.reasons
    actual, work = match("target " + "x" * (CHUNK_SIZE * 10), "target", budget=1)
    assert actual == 0 and not work.reasons


def test_streamed_nfc_agrees_with_standard_normalization_for_canonical_sequences():
    # Seeded combinations exercise composition blocking, reordering, exclusions,
    # Hangul, supplementary characters, and characters with several decompositions.
    randomizer = random.Random(822)
    alphabet = "aAeéßİ\u0344\u0345\u0301\u0300\u0315\u0323\u1100\u1161\u11a8각𝄞 \t\n"
    for _ in range(250):
        text = "".join(randomizer.choices(alphabet, k=80))
        canonical, result = _CanonicalText(), []
        for offset in range(0, len(text), 7):
            result.extend(canonical.feed(text[offset:offset + 7], offset))
        result.extend(canonical.finish())
        assert "".join(char for char, _ in result) == normalize("NFC", text)
        for phrase in (text, text[2:9], "no-match"):
            if normalize_phrase(phrase):
                actual, _ = match(text, phrase)
                assert (actual is not None) == (normalize_phrase(phrase) in normalize_phrase(text))


@pytest.mark.parametrize("chunk_size", [1, 2, 5, 17, 4096])
def test_bulk_ascii_agrees_with_unicode_stream_offsets_and_cutoffs(monkeypatch, chunk_size):
    monkeypatch.setattr(lexical, "CHUNK_SIZE", chunk_size)

    def reference(text, phrase, work):
        canonical, matcher = _CanonicalText(), lexical._PhraseMatcher(phrase)
        for offset in range(0, len(text), chunk_size):
            if not work.spend():
                return None
            found = matcher.feed(canonical.feed(text[offset:offset + chunk_size], offset))
            if found is not None:
                return found
        return matcher.feed(canonical.finish())

    randomizer = random.Random(822)
    pieces = ["queued", "batch", "ADMISSION", "abababa", "sealed bag", "e\u0301", "Straße",
              "\u1100\u1161\u11a8", "\u0cc6\u0cc2\u0cd5", "a\u0315\u0300", " ", "\t\r\n", "\x1c"]
    samples = [("queued" + " \t\r\n" * 2100 + "batch", "queued batch"),
               ("x" * 4095 + "e\u0301 rest", "e"), ("abababa" * 700 + "c", "ababac")]
    for _ in range(80):
        text = "".join(randomizer.choices(pieces, k=30))
        samples.extend((text, phrase) for phrase in (text[3:21], "queued batch", "absent phrase"))
    for text, phrase in samples:
        phrase = normalize_phrase(phrase)
        for budget in (1, 3, 20000):
            expected_work, actual_work = (QueryWork(budget, SimpleNamespace()) for _ in range(2))
            expected = reference(text, phrase, expected_work)
            actual = first_match(text, 0, len(text), phrase, actual_work)
            assert (actual, actual_work.used, actual_work.reasons) == (
                expected, expected_work.used, expected_work.reasons), (text, phrase, budget)


def test_ascii_misses_map_only_bounded_suffixes(monkeypatch):
    inspected = 0
    original = lexical._PhraseMatcher.feed

    def count(self, characters):
        def counted():
            nonlocal inspected
            for item in characters:
                inspected += 1
                yield item
        return original(self, counted())

    monkeypatch.setattr(lexical._PhraseMatcher, "feed", count)
    text = ("A queued batch needs admission before a sealed bag.\n" * 1000)[:CHUNK_SIZE * 10]
    actual, work = match(text, "absent phrase")
    assert actual is None and work.used == 10 and not work.reasons
    assert inspected < 10 * (len("absent phrase") + 2)
