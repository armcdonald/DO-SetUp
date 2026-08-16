Feature: Provision student accounts
  As a system administrator
  I want to provision student accounts from a roster
  So that every student in a cohort gets a working account without manual per-student setup

  Background:
    Given the config file "tests/data/config.yaml"

  Scenario: Provisioning a clean roster creates one account per student
    Given the roster file "tests/data/roster.yaml"
    When I run "provision_students_procedural.py" with the roster
    Then every student in the roster has a shell account
    And every student has a Docker socket proxy scoped to only their own containers
    And every student has a MySQL user and a "<username>_db" database
    And every student has an nginx static location block for "~<username>"
    And every student receives a credentials email

  Scenario: Two students who would share a username get disambiguated
    Given the roster file "tests/data/roster.yaml"
    And "John Smith" and "Jane Smith" are both in "yr1-bits"
    When I run "provision_students_procedural.py" with the roster
    Then "John Smith" is assigned the username "jsmith"
    And "Jane Smith" is assigned the username "jsmith2"

  Scenario: An invalid SSH key submission is rejected
    Given a student submits an SSH key from "tests/data/ssh_keys/invalid_private_key_submitted.txt"
    When I run "provision_students_procedural.py" for that student
    Then the script raises a validation error
    And no shell account is created for that student

  Scenario: A valid ed25519 key is accepted
    Given a student submits an SSH key from "tests/data/ssh_keys/valid_ed25519.pub"
    When I run "provision_students_procedural.py" for that student
    Then the shell account is created with that key installed

  Scenario: Re-running against the same roster is safe
    Given the roster file "tests/data/roster.yaml"
    And the roster has already been provisioned once
    When I run "provision_students_procedural.py" with the roster again
    Then no duplicate accounts are created
    And no errors are raised

  Scenario: A dry run previews without making changes
    Given the roster file "tests/data/roster.yaml"
    When I run "provision_students_procedural.py" with the "--dry-run" flag
    Then a preview of the planned accounts is printed
    And no shell accounts, MySQL users, or nginx blocks are actually created
    And no credentials emails are sent

  Scenario: A malformed roster entry is reported clearly
    Given the roster file "tests/data/roster_invalid.yaml"
    When I run "provision_students_procedural.py" with the roster
    Then the script reports the entry missing an email address
    And the script does not silently skip it
