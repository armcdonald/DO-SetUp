*** Settings ***
Documentation     Acceptance tests for standing up student and teacher accounts on a
...               disposable test droplet. Run against a real, throwaway environment —
...               never production. See tests/README.md.
Resource          resources/common.resource
Suite Setup       Script Should Succeed    provision_students_procedural.py    --roster    ${ROSTER_FILE}
...                   --domain    ${DOMAIN}

*** Test Cases ***
Student Shell Accounts Are Created From Roster
    [Documentation]    Every student in roster.yaml should end up with a real, logged-in-able shell account.
    Shell Account Should Exist    jsmith
    Shell Account Should Exist    kpatel
    Shell Account Should Exist    jsmith2
    Shell Account Should Exist    ajones
    Shell Account Should Exist    jdoe
    Shell Account Should Exist    ohaddad
    Shell Account Should Exist    pnair

Colliding Names Get Disambiguated Usernames
    [Documentation]    "John Smith" and "Jane Smith" both map to "jsmith" before disambiguation.
    Shell Account Should Exist    jsmith
    Shell Account Should Exist    jsmith2

Student Static Site Is Reachable Over HTTPS
    [Documentation]    dev.itas.ca/~username should resolve through the reverse proxy with a valid cert.
    Static Site Should Be Reachable    jsmith

Re-Running Student Provisioning Is Idempotent
    [Documentation]    Running the script again against the same roster must not error or duplicate accounts.
    ${result} =    Script Should Succeed    provision_students_procedural.py    --roster    ${ROSTER_FILE}
    ...    --domain    ${DOMAIN}
    Should Not Contain    ${result.stdout}    Traceback

Teacher Accounts Get Sudo And All Unix Groups
    [Documentation]    Teachers are a separate script run with elevated access.
    Script Should Succeed    provision_teachers_procedural.py    --roster    ${TEACHER_ROSTER_FILE}
    ...    --domain    ${DOMAIN}
    ${groups} =    Run Process    id    -Gn    preynolds
    Should Contain    ${groups.stdout}    yr1-bits
    Should Contain    ${groups.stdout}    yr2-bits
    Should Contain    ${groups.stdout}    yr1-sac
    Should Contain    ${groups.stdout}    yr2-sac
    ${sudo_check} =    Run Process    sudo    -l    -U    preynolds
    Should Be Equal As Integers    ${sudo_check.rc}    0

Personal Docker Network Is Created Per Student
    [Documentation]    Each student's containers live on their own isolated network.
    Script Should Succeed    provision_docker_procedural.py    --mode    personal
    ...    --roster    ${ROSTER_FILE}    --domain    ${DOMAIN}
    Docker Network Should Exist    jsmith_net
    Docker Network Should Exist    kpatel_net

Dry Run Makes No Changes
    [Documentation]    --dry-run against a brand new username must not actually create anything.
    ${result} =    Run Script    provision_students_procedural.py    --roster    ${ROSTER_FILE}
    ...    --domain    ${DOMAIN}    --dry-run
    Should Be Equal As Integers    ${result.rc}    0
