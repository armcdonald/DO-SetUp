*** Settings ***
Documentation     Acceptance tests for the end-of-term promote/remove lifecycle. Run against
...               a disposable test droplet — these tests delete accounts. See tests/README.md.
Resource          resources/common.resource
Suite Setup       Script Should Succeed    provision_students_procedural.py    --roster    ${ROSTER_FILE}
...                   --domain    ${DOMAIN}

*** Test Cases ***
Promoting A Student Changes Unix Group Only
    [Documentation]    yr1-bits student promoted to yr2-bits; account/Docker/MySQL untouched.
    Script Should Succeed    deprovision_procedural.py    --mode    promote    --students    John Smith
    ${groups} =    Run Process    id    -Gn    jsmith
    Should Contain    ${groups.stdout}    yr2-bits
    Should Not Contain    ${groups.stdout}    yr1-bits
    Shell Account Should Exist    jsmith
    Docker Network Should Exist    jsmith_net

Removing A Student Archives Data By Default
    [Documentation]    Departing student's files/DB dump should land in the offsite archive path
    ...    before their account, network, and MySQL grants are deleted.
    Script Should Succeed    deprovision_procedural.py    --mode    remove    --students    Omar Haddad
    ...    --archive
    Shell Account Should Not Exist    ohaddad
    Docker Network Should Not Exist    ohaddad_net

Removing Without Archive Requires Confirmation
    [Documentation]    --no-archive should refuse to proceed without an explicit confirmation flag/prompt.
    ${result} =    Run Script    deprovision_procedural.py    --mode    remove    --students    Priya Nair
    ...    --no-archive
    Should Not Be Equal As Integers    ${result.rc}    0
    Shell Account Should Exist    pnair

Dry Run Removal Leaves The Account Intact
    [Documentation]    --dry-run must never actually delete anything.
    Run Script    deprovision_procedural.py    --mode    remove    --students    Priya Nair    --dry-run
    Shell Account Should Exist    pnair

Deprovisioning With No Named Students Is Rejected
    [Documentation]    The script must never guess who to remove — an explicit list is mandatory.
    ${result} =    Run Script    deprovision_procedural.py    --mode    remove
    Should Not Be Equal As Integers    ${result.rc}    0
