Feature: Deprovision and update project groups
  As a system administrator
  I want to update or tear down project groups independently of student accounts
  So that group membership can change every assignment without a full deprovisioning cycle

  Background:
    Given the config file "tests/data/config.yaml"
    And the groups file "tests/data/groups.yaml"
    And the roster file "tests/data/roster.yaml"

  Scenario: Update mode treats groups.yaml as the complete current state
    Given the group "pez" previously contained "John Smith", "Jane Doe", and "Karen Patel"
    And the updated groups file "tests/data/groups_update.yaml" no longer lists "Karen Patel" in "pez"
    When I run "deprovision_groups_procedural.py --mode update" with the updated groups file
    Then "Karen Patel" loses access to the "pez" MySQL schema immediately
    And "John Smith" and "Jane Doe" keep their access to "pez"

  Scenario: Update mode adds new members cleanly
    Given the updated groups file "tests/data/groups_update.yaml" adds "Jane Doe" to "pass"
    When I run "deprovision_groups_procedural.py --mode update" with the updated groups file
    Then "Jane Doe" gains access to the "pass" MySQL schema
    And "Jane Doe" keeps her existing access to "pez"

  Scenario: A group entirely absent from the updated file is torn down
    Given the group "flux" existed in the previous groups file
    And "flux" does not appear at all in "tests/data/groups_update.yaml"
    When I run "deprovision_groups_procedural.py --mode update" with the updated groups file
    Then the "flux" Docker network is removed
    And the "flux" MySQL account is removed

  Scenario: Teardown archives group data by default
    When I run "deprovision_groups_procedural.py --mode teardown --archive" for group "pez"
    Then the "pez" Docker network, MySQL account, nginx block, and deploy key are all removed
    And the group's files and MySQL schema are archived to the configured offsite path first
    And a confirmation email is sent

  Scenario: Wiping a group without archiving requires explicit confirmation
    When I run "deprovision_groups_procedural.py --mode teardown --wipe" for group "pez"
    Then the script requires explicit confirmation before proceeding
    And nothing is removed until confirmation is given

  Scenario: Cross-referencing runs on every update, not just first provisioning
    Given the updated groups file "tests/data/groups_update.yaml"
    And the roster file "tests/data/roster.yaml"
    When I run "deprovision_groups_procedural.py --mode update" with the updated groups file
    Then unassigned students are reported as warnings
    And unrecognized names are flagged with fuzzy match suggestions
    And students in multiple groups are flagged for confirmation
