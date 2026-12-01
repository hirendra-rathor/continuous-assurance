"""Stream literal NFC/casefold/whitespace matching with original text offsets.

Canonical combining sequences may cross work chunks. A sequence is emitted only
when its normalization is stable; a work cutoff never flushes an unfinished
sequence as if it were the end of the field. Only inspected text is retained.
"""

from collections import deque
import re
from unicodedata import combining, normalize

CHUNK_SIZE = 4096


def normalize_phrase(text):
    return " ".join(normalize("NFC", text).casefold().split())


class _CanonicalText:
    def __init__(self):
        self.pending = []

    def _finish_sequence(self):
        # NFD decomposition supplies canonical equivalence; stable ordering
        # preserves equal combining classes without quadratic insertion scans.
        ordered = sorted(self.pending, key=lambda item: combining(item[0]))
        self.pending = []
        result, starter, previous_class = [], None, 0
        for char, origin in ordered:
            current_class = combining(char)
            if starter is not None and (previous_class == 0 or previous_class < current_class):
                composed = normalize("NFC", result[starter][0] + char)
                if len(composed) == 1:
                    result[starter] = composed, min(result[starter][1], origin)
                    continue
            if current_class == 0:
                starter = len(result)
            result.append((char, origin))
            previous_class = current_class
        return result

    def feed(self, text, offset):
        for position, original in enumerate(text, offset):
            for char in normalize("NFD", original):
                if combining(char) == 0 and self.pending:
                    # Hangul L/V/T compose across zero-class boundaries.
                    if len(self.pending) == 1:
                        composed = normalize("NFC", self.pending[0][0] + char)
                        if len(composed) == 1:
                            self.pending[0] = composed, min(self.pending[0][1], position)
                            continue
                    yield from self._finish_sequence()
                self.pending.append((char, position))

    def finish(self):
        return self._finish_sequence()


class _PhraseMatcher:
    def __init__(self, phrase):
        self.phrase, self.matched = phrase, 0
        self.origins = deque(maxlen=len(phrase))
        self.seen, self.space = False, None
        # KMP bounds repeated-prefix matching without repeatedly rescanning text.
        self.prefix = [0] * len(phrase)
        length = 0
        for position in range(1, len(phrase)):
            while length and phrase[position] != phrase[length]:
                length = self.prefix[length - 1]
            if phrase[position] == phrase[length]:
                length += 1
            self.prefix[position] = length

    def _accept(self, char, origin):
        self.origins.append(origin)
        while self.matched and char != self.phrase[self.matched]:
            self.matched = self.prefix[self.matched - 1]
        if char == self.phrase[self.matched]:
            self.matched += 1
        if self.matched == len(self.phrase):
            # Reordered combining characters can have non-monotone origins.
            return min(self.origins)
        return None

    def feed(self, characters):
        for original, origin in characters:
            for char in original.casefold():
                if char.isspace():
                    if self.seen and self.space is None:
                        self.space = origin
                    continue
                if self.space is not None:
                    self._accept(" ", self.space)  # A trimmed phrase cannot end in a space.
                    self.space = None
                self.seen = True
                match = self._accept(char, origin)
                if match is not None:
                    return match
        return None

    def feed_ascii(self, text, offset):
        """Bulk-check stable ASCII; map offsets only for a hit or suffix."""
        words = text.lower().split()
        if not words:
            if text and self.seen and self.space is None:
                self.space = offset
            return None
        leading_space = self.seen and (self.space is not None or text[0].isspace())
        normalized = " ".join(words)
        candidate = self.phrase[:self.matched] + (" " if leading_space else "") + normalized
        if len(normalized) < len(self.phrase) or self.phrase in candidate:
            return self.feed((char, offset + i) for i, char in enumerate(text))

        # A future match can start only in the last phrase-length normalized
        # characters. Locate that suffix by words so long whitespace runs do
        # not make a fixed raw-character overlap lose a cross-run match.
        end = len(text.rstrip())
        start, remaining = end, len(self.phrase)
        for word in reversed(words):
            start -= min(len(word), remaining)
            remaining -= len(word)
            if remaining <= 0:
                break
            start = len(text[:start].rstrip())
            remaining -= 1
        self.matched, self.seen, self.space = 0, False, None
        self.origins.clear()
        self.feed((char, offset + i) for i, char in enumerate(text[start:end], start))
        if end < len(text):
            self.space = offset + end
        return None


def first_match(text, start, end, phrase, work):
    """Return an original offset within this field, or None (possibly cut off)."""
    canonical, matcher = _CanonicalText(), _PhraseMatcher(phrase)
    for offset in range(start, end, CHUNK_SIZE):
        if not work.spend():
            return None
        chunk = text[offset:min(offset + CHUNK_SIZE, end)]
        for run in re.finditer(r"[\x00-\x7f]+|[^\x00-\x7f]+", chunk):
            value, origin = run.group(), offset - start + run.start()
            if value.isascii():
                match = matcher.feed(canonical.feed(value[:1], origin))
                if match is None:
                    match = matcher.feed_ascii(value[:-1], origin)
                # The next run or chunk may compose a mark with this starter.
                canonical.pending = [(value[-1], origin + len(value) - 1)]
            else:
                match = matcher.feed(canonical.feed(value, origin))
            if match is not None:
                return match
    return matcher.feed(canonical.finish())
