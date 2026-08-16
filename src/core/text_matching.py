"""The one fuzzy-name-matching implementation, shared by all three paradigms.

Backed by rapidfuzz's Levenshtein-based ratio scorer. Used to catch typos
when cross-referencing groups.yaml against the roster (e.g. "Jane Smyth"
-> "Jane Smith"), per DESIGN.md.
"""
from rapidfuzz import fuzz, process


def fuzzy_match(name, candidates, threshold=0.8):
    """Find the closest match for `name` among `candidates`, if any is close enough.

    Args:
        name: The name to match (possibly misspelled).
        candidates: Iterable of known-good names to match against.
        threshold: Minimum similarity ratio (0-1) required to count as a match.

    Returns:
        The best-matching candidate string, or None if nothing clears the
        threshold (or `candidates` is empty).
    """
    candidates = list(candidates)
    if not candidates:
        return None

    result = process.extractOne(name, candidates, scorer=fuzz.ratio)
    if result is None:
        return None

    best_candidate, score, _ = result
    if (score / 100) >= threshold:
        return best_candidate
    return None
