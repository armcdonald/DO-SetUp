Feature: Provision teacher accounts
  As a system administrator
  I want to provision teacher accounts separately from students
  So that instructors get elevated access without running the student script

  Background:
    Given the config file "tests/data/config.yaml"
    And the teacher roster file "tests/data/teacher_roster.yaml"

  Scenario: A teacher account gets sudo and all four Unix groups
    When I run "provision_teachers_procedural.py" with the teacher roster
    Then "Pat Reynolds" has a shell account with sudo
    And "Pat Reynolds" is a member of "yr1-bits", "yr2-bits", "yr1-sac", and "yr2-sac"
    And "Pat Reynolds" has full MySQL privileges
    And "Pat Reynolds" receives a credentials email

  Scenario: Teacher SSH keys are validated the same way as student keys
    Given a teacher submits an SSH key from "tests/data/ssh_keys/invalid_private_key_submitted.txt"
    When I run "provision_teachers_procedural.py" for that teacher
    Then the script raises a validation error

  Scenario: Teacher provisioning does not require a group key in the roster
    Given the teacher roster file "tests/data/teacher_roster.yaml"
    Then every entry has only a name and an email
    When I run "provision_teachers_procedural.py" with the teacher roster
    Then provisioning succeeds without a "group" field present
