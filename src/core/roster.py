"""The one roster-parsing implementation, shared by all three paradigms.

Parsing and validating roster.yaml has exactly one correct behavior
(what counts as a valid entry, which group keys exist, what counts as a
duplicate) — it isn't part of the procedural/OOP/functional comparison,
so it lives here rather than being reimplemented per paradigm. Notably,
the functional paradigm needs this without having its own
`provision_students.py` at all (DESIGN.md only calls for a functional
`provision_docker.py`), which is the clearest sign this belongs in core.
"""
import yaml
from pydantic import ValidationError

from src.core.config_schema import RosterEntryModel

#: The four Unix groups every student roster entry must fall under.
VALID_ROSTER_KEYS = ("yr1-bits", "yr2-bits", "yr1-sac", "yr2-sac")


def load_roster(path):
    """Load and validate the student roster YAML file.

    Every entry is validated against `RosterEntryModel` (catching a
    missing/malformed email or an unexpected field), every top-level key
    is checked against `VALID_ROSTER_KEYS`, and duplicate email addresses
    across the whole roster are rejected.

    Args:
        path: Path to roster.yaml.

    Returns:
        Dict mapping roster key (e.g. "yr1-bits") to a list of validated
        student entry dicts, each with "name", "email", and
        "ssh_public_key" (possibly None).

    Raises:
        ValueError: If a roster key is unrecognized, an entry fails
            validation, or an email address is used more than once.
            (pydantic.ValidationError, raised for per-entry validation
            failures, is itself a ValueError subclass.)
    """
    with open(path) as f:
        roster = yaml.safe_load(f) or {}

    seen_emails = {}
    validated_roster = {}

    for roster_key, entries in roster.items():
        if roster_key not in VALID_ROSTER_KEYS:
            raise ValueError(
                f"'{roster_key}' is not a recognized roster group — expected "
                f"one of {', '.join(VALID_ROSTER_KEYS)}."
            )

        validated_entries = []
        for entry in entries or []:
            try:
                validated_entry = RosterEntryModel(**entry)
            except ValidationError as exc:
                raise ValueError(
                    f"Roster entry under '{roster_key}' failed validation: {exc}"
                ) from exc

            if validated_entry.email in seen_emails:
                raise ValueError(
                    f"Email '{validated_entry.email}' is used by more than one "
                    f"roster entry ('{seen_emails[validated_entry.email]}' and "
                    f"'{validated_entry.name}')."
                )
            seen_emails[validated_entry.email] = validated_entry.name
            validated_entries.append(validated_entry.model_dump())

        validated_roster[roster_key] = validated_entries

    return validated_roster


def load_teacher_roster(path):
    """Load the flat teacher roster YAML file (no group key required).

    Args:
        path: Path to the teacher roster YAML file.

    Returns:
        List of validated teacher entry dicts, each with "name", "email",
        and "ssh_public_key" (possibly None).

    Raises:
        ValueError: If an entry fails validation or an email address is
            used more than once.
    """
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    # Accept either a flat list at the top level, or a single "teachers" key.
    entries = data.get("teachers", []) if isinstance(data, dict) else data

    seen_emails = {}
    validated_entries = []
    for entry in entries or []:
        try:
            validated_entry = RosterEntryModel(**entry)
        except ValidationError as exc:
            raise ValueError(f"Teacher roster entry failed validation: {exc}") from exc

        if validated_entry.email in seen_emails:
            raise ValueError(
                f"Email '{validated_entry.email}' is used by more than one "
                f"teacher roster entry."
            )
        seen_emails[validated_entry.email] = validated_entry.name
        validated_entries.append(validated_entry.model_dump())

    return validated_entries
