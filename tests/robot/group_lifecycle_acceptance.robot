*** Settings ***
Documentation     Acceptance tests for the project-group lifecycle: creation, mid-assignment
...               membership updates, and teardown. Run against a disposable test droplet.
...               See tests/README.md.
Resource          resources/common.resource
Suite Setup       Script Should Succeed    provision_students_procedural.py    --roster    ${ROSTER_FILE}
...                   --domain    ${DOMAIN}

*** Test Cases ***
Group Docker Network And MySQL Account Are Created
    [Documentation]    provision_docker_procedural.py --mode group should stand up one network per group.
    Script Should Succeed    provision_docker_procedural.py    --mode    group
    ...    --groups    ${GROUPS_FILE}    --roster    ${ROSTER_FILE}    --domain    ${DOMAIN}
    Docker Network Should Exist    pez_net
    Docker Network Should Exist    pass_net
    MySQL Database Should Exist    pez

Unassigned Student Produces A Warning Not A Failure
    [Documentation]    Omar Haddad is in roster.yaml but not in groups.yaml — should warn, not fail the run.
    ${result} =    Run Script    provision_docker_procedural.py    --mode    group
    ...    --groups    ${GROUPS_FILE}    --roster    ${ROSTER_FILE}    --domain    ${DOMAIN}    --dry-run
    Should Be Equal As Integers    ${result.rc}    0
    Should Contain    ${result.stdout}    Omar Haddad

Near Miss Name Is Flagged With A Suggestion
    [Documentation]    "Jane Smyth" in groups.yaml's "flux" group should be flagged against "Jane Smith".
    ${result} =    Run Script    provision_docker_procedural.py    --mode    group
    ...    --groups    ${GROUPS_FILE}    --roster    ${ROSTER_FILE}    --domain    ${DOMAIN}    --dry-run
    Should Contain    ${result.stdout}    Jane Smyth
    Should Contain    ${result.stdout}    Jane Smith

Student In Multiple Groups Is Flagged
    [Documentation]    "Karen Patel" appears in both "pez" and "flux" in groups.yaml.
    ${result} =    Run Script    provision_docker_procedural.py    --mode    group
    ...    --groups    ${GROUPS_FILE}    --roster    ${ROSTER_FILE}    --domain    ${DOMAIN}    --dry-run
    Should Contain    ${result.stdout}    Karen Patel

Updating Group Membership Removes Access For Dropped Members
    [Documentation]    groups_update.yaml drops Karen Patel from "pez" — access should be revoked immediately.
    Script Should Succeed    provision_docker_procedural.py    --mode    group
    ...    --groups    ${GROUPS_FILE}    --roster    ${ROSTER_FILE}    --domain    ${DOMAIN}
    Script Should Succeed    deprovision_groups_procedural.py    --groups    ${GROUPS_UPDATE_FILE}
    ...    --mode    update
    ${result} =    Run Process    mysql    -N    -e
    ...    SELECT 1 FROM information_schema.SCHEMA_PRIVILEGES WHERE GRANTEE LIKE "'kpatel'%%" AND TABLE_SCHEMA='pez';
    ...    shell=True
    Should Be Empty    ${result.stdout}

Group Absent From Updated File Is Torn Down
    [Documentation]    "flux" is not present at all in groups_update.yaml and should be removed entirely.
    Docker Network Should Not Exist    flux_net

Group Teardown Archives Before Removing
    [Documentation]    Explicit teardown with --archive should remove all group resources.
    Script Should Succeed    deprovision_groups_procedural.py    --groups    ${GROUPS_FILE}
    ...    --mode    teardown    --archive
    Docker Network Should Not Exist    pass_net
