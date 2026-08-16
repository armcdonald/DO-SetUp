Feature: Provision MySQL databases
  As a system administrator
  I want to provision personal, shared, and seeded databases
  So that students and groups get the right level of database access without manual grants

  Background:
    Given the config file "tests/data/config.yaml"
    And a self-hosted MySQL container with root access

  Scenario: Personal mode creates a default database and wildcard grant
    When I run "provision_mysql_procedural.py --mode personal" for student "jsmith"
    Then a database named "jsmith_db" exists
    And "jsmith" has a wildcard grant on "jsmith_%"

  Scenario: Shared mode grants read-only access to a Unix group
    When I run "provision_mysql_procedural.py --mode shared" for database "readonly_catalog" granted to group "yr1-bits"
    Then members of "yr1-bits" have SELECT-only access to "readonly_catalog"
    And members of "yr1-bits" cannot write to "readonly_catalog"

  Scenario: Shared mode can grant access to every student
    When I run "provision_mysql_procedural.py --mode shared" for database "readonly_catalog" granted to "all"
    Then every student has SELECT-only access to "readonly_catalog"

  Scenario: Seeded mode clones a template database per student
    When I run "provision_mysql_procedural.py --mode seeded" for student "jsmith" with template "midterm_template"
    Then a database named "jsmith_midterm_template" exists as a clone of "midterm_template"
    And "jsmith" has full read/write access to "jsmith_midterm_template"
    And "jsmith" does not have write access to "midterm_template" itself

  Scenario: Teardown revokes access and removes the account
    Given "jsmith" has a personal database and grants
    When I run "provision_mysql_procedural.py --teardown" for student "jsmith"
    Then all grants for "jsmith" are revoked
    And any seeded copies belonging to "jsmith" are dropped
    And the MySQL user "jsmith" no longer exists
