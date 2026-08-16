"""Exposes every OOP domain class as a single, flat import surface.

Usage:
    from src.oop.classes import Student, StudentProvisioner

Each class lives in its own file in this package; this module just
re-exports them so callers don't need to know the internal file layout.
"""
from .config_loader import ConfigLoader
from .docker_network import DockerNetwork
from .docker_provisioner import DockerProvisioner
from .fuzzy_matcher import FuzzyMatcher
from .group import Group
from .group_lifecycle_manager import GroupLifecycleManager
from .mysql_account import MySQLAccount
from .mysql_connection import MySQLConnection
from .mysql_provisioner import MySQLProvisioner
from .nginx_config import NginxConfig
from .ssh_key_validator import SshKeyValidator
from .student import Student
from .student_lifecycle_manager import StudentLifecycleManager
from .student_provisioner import StudentProvisioner
from .teacher import Teacher
from .teacher_provisioner import TeacherProvisioner
from .username_generator import UsernameGenerator

__all__ = [
    "ConfigLoader",
    "DockerNetwork",
    "DockerProvisioner",
    "FuzzyMatcher",
    "Group",
    "GroupLifecycleManager",
    "MySQLAccount",
    "MySQLConnection",
    "MySQLProvisioner",
    "NginxConfig",
    "SshKeyValidator",
    "Student",
    "StudentLifecycleManager",
    "StudentProvisioner",
    "Teacher",
    "TeacherProvisioner",
    "UsernameGenerator",
]
