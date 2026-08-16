"""Defines FuzzyMatcher, the OOP wrapper around fuzzy name matching."""
from src.core.text_matching import fuzzy_match


class FuzzyMatcher:
    """Matches a possibly-misspelled name against a pool of known-good candidates.

    Wraps the procedural `fuzzy_match` helper (Levenshtein-distance-based
    similarity) behind an object that holds a fixed similarity threshold,
    so a single configured matcher can be reused across many lookups.
    """

    def __init__(self, threshold=0.8):
        """Initialize the matcher with a minimum similarity threshold.

        Args:
            threshold: Minimum similarity ratio (0-1) required to count
                as a match.
        """
        self._threshold = threshold

    def match(self, name, candidates):
        """Find the closest match for `name` among `candidates`.

        Args:
            name: The name to match (possibly misspelled).
            candidates: Iterable of known-good names to match against.

        Returns:
            The best-matching candidate string, or None if nothing clears
            this matcher's threshold.
        """
        return fuzzy_match(name, candidates, threshold=self._threshold)

    @property
    def threshold(self):
        """Return the configured similarity threshold."""
        return self._threshold
