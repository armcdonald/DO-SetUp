"""Defines StudentProvisioner, the orchestrator for provisioning a whole roster."""
from src.core.roster import load_roster

from .student import Student
from .username_generator import UsernameGenerator


class StudentProvisioner:
    """Orchestrates provisioning every student in a roster file.

    Loads the roster, builds one Student object per entry, assigns each
    a collision-free username via a shared UsernameGenerator, and
    provisions them in roster order. This is the "Provisioner orchestrator
    class" fed by argparse, per DESIGN.md's OOP intent.
    """

    def __init__(self, config):
        """Initialize the provisioner with a merged config and a fresh username generator.

        Args:
            config: Merged config dict.
        """
        self._config = config
        self._username_generator = UsernameGenerator()
        self._students = []

    @property
    def students(self):
        """Return the Student objects built by the last provision_from_roster() call."""
        return list(self._students)

    def provision_from_roster(self, roster_path, dry_run=False):
        """Provision every student listed in a roster file.

        Args:
            roster_path: Path to roster.yaml.
            dry_run: If True, preview only.

        Returns:
            List of per-student result dicts, in roster order.
        """
        roster = load_roster(roster_path)
        self._students = []
        results = []

        for roster_key, entries in roster.items():
            for entry in entries or []:
                student = Student(
                    entry["name"],
                    entry["email"],
                    roster_key,
                    self._config,
                    ssh_public_key=entry.get("ssh_public_key"),
                )
                student.assign_username(self._username_generator)
                self._students.append(student)
                results.append(student.provision(dry_run=dry_run))

        return results
