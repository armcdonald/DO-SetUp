"""Defines TeacherProvisioner, the orchestrator for provisioning the teacher roster."""
from src.core.roster import load_teacher_roster

from .teacher import Teacher


class TeacherProvisioner:
    """Orchestrates provisioning every teacher in a teacher roster file.

    Simpler than StudentProvisioner since teachers don't need username
    collision handling across a shared pool the same way (a teacher's
    username is derived directly, not shared with the student pool).
    """

    def __init__(self, config):
        """Initialize the provisioner with a merged config.

        Args:
            config: Merged config dict.
        """
        self._config = config
        self._teachers = []

    @property
    def teachers(self):
        """Return the Teacher objects built by the last provision_from_roster() call."""
        return list(self._teachers)

    def provision_from_roster(self, roster_path, dry_run=False):
        """Provision every teacher listed in a teacher roster file.

        Args:
            roster_path: Path to the teacher roster YAML file.
            dry_run: If True, preview only.

        Returns:
            List of per-teacher result dicts.
        """
        entries = load_teacher_roster(roster_path)
        self._teachers = []
        results = []

        for entry in entries:
            teacher = Teacher(
                entry["name"], entry["email"], self._config,
                ssh_public_key=entry.get("ssh_public_key"),
            )
            self._teachers.append(teacher)
            results.append(teacher.provision(dry_run=dry_run))

        return results
