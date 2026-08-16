Feature: Deprovision and promote students
  As a system administrator
  I want to promote continuing students and remove departing students
  So that term boundaries are handled safely and consistently

  Background:
    Given the config file "tests/data/config.yaml"
    And the roster file "tests/data/roster.yaml"

  Scenario: Promoting a yr1 student moves them to the matching yr2 group
    Given "John Smith" is in "yr1-bits"
    When I run "deprovision_procedural.py --mode promote" for "John Smith"
    Then "John Smith" is now in "yr2-bits"
    And "John Smith" is no longer in "yr1-bits"

  Scenario: Promotion never touches the account, Docker, or MySQL data
    Given "Jane Doe" is in "yr1-sac"
    When I run "deprovision_procedural.py --mode promote" for "Jane Doe"
    Then "Jane Doe" keeps her existing shell account untouched
    And "Jane Doe" keeps her existing Docker network untouched
    And "Jane Doe" keeps her existing MySQL databases untouched

  Scenario: Removing a student archives their data by default
    Given "Omar Haddad" is a departing student
    When I run "deprovision_procedural.py --mode remove" for "Omar Haddad"
    Then "Omar Haddad" static files are archived to the configured offsite path
    And a MySQL dump of "Omar Haddad" databases is archived
    And "Omar Haddad" shell account is deleted
    And "Omar Haddad" Docker network is removed
    And "Omar Haddad" MySQL user and schemas are removed
    And "Omar Haddad" nginx blocks are removed
    And a confirmation email is sent

  Scenario: Removing without archiving requires explicit confirmation
    Given "Omar Haddad" is a departing student
    When I run "deprovision_procedural.py --mode remove --no-archive" for "Omar Haddad"
    Then the script requires explicit confirmation before proceeding
    And nothing is deleted until confirmation is given

  Scenario: A dry run previews removal without deleting anything
    Given "Omar Haddad" is a departing student
    When I run "deprovision_procedural.py --mode remove --dry-run" for "Omar Haddad"
    Then a preview of what would be removed is printed
    And "Omar Haddad" shell account still exists afterward

  Scenario: Deprovisioning always requires an explicit named list
    When I run "deprovision_procedural.py --mode remove" with no named students
    Then the script raises an error
    And no students are removed by inference or bulk assumption
