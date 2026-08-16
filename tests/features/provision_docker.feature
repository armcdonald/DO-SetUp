Feature: Provision Docker environments (personal and group)
  As a system administrator
  I want to provision isolated Docker networks for students and project groups
  So that container port numbers can be reused safely and routing "just works"

  Background:
    Given the config file "tests/data/config.yaml"

  Scenario: Personal mode creates an isolated network per student
    Given the roster file "tests/data/roster.yaml"
    When I run "provision_docker_procedural.py" with "--mode personal"
    Then each student has a Docker network named "<username>_net"
    And each student has nginx location blocks for container slots c1 through c9
    And each student receives an instruction sheet with both "docker run" and compose examples

  Scenario: Group mode creates one network per project group
    Given the groups file "tests/data/groups.yaml"
    And the roster file "tests/data/roster.yaml"
    When I run "provision_docker_procedural.py" with "--mode group"
    Then the group "pez" has a Docker network named "pez_net"
    And the group "pez" has a MySQL account
    And each member of "pez" is granted access to the "pez" MySQL schema
    And the group "pez" has a deploy key chrooted to the "pez" directory
    And the group "pez" has a GitHub Actions workflow generated

  Scenario: A student not listed in any group produces a warning, not an error
    Given the groups file "tests/data/groups.yaml"
    And the roster file "tests/data/roster.yaml"
    And "Omar Haddad" is in the roster but not listed in any group
    When I run "provision_docker_procedural.py" with "--mode group" and "--dry-run"
    Then the output includes a warning that "Omar Haddad" is unassigned
    And the run does not fail

  Scenario: A near-miss name in groups.yaml is flagged with a fuzzy match suggestion
    Given the groups file "tests/data/groups.yaml"
    And the roster file "tests/data/roster.yaml"
    And the group "flux" lists "Jane Smyth" who is not in the roster
    When I run "provision_docker_procedural.py" with "--mode group" and "--dry-run"
    Then the output flags "Jane Smyth" as unrecognized
    And suggests "Jane Smith" as the likely intended match

  Scenario: A student listed in more than one group is flagged for confirmation
    Given the groups file "tests/data/groups.yaml"
    And "Karen Patel" is listed in both "pez" and "flux"
    When I run "provision_docker_procedural.py" with "--mode group" and "--dry-run"
    Then the output flags "Karen Patel" as belonging to multiple groups
    And requires instructor confirmation before proceeding

  Scenario: Cross-program and cross-year students can share a group
    Given "Karen Patel" is in "yr1-bits" and "Priya Nair" is in "yr2-sac"
    And both are listed in the same group in "groups.yaml"
    When I run "provision_docker_procedural.py" with "--mode group"
    Then the group is provisioned successfully
    And Unix group membership is unaffected
