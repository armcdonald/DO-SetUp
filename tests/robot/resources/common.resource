*** Settings ***
Documentation     Shared keywords and variables for the ITAS droplet acceptance suites.
...               These suites are meant to run against a disposable test droplet/VM,
...               never against the production environment. They call the *procedural*
...               scripts directly via the command line and then verify real system
...               state (accounts, Docker networks, MySQL grants, nginx config, HTTPS
...               responses) — see tests/README.md for prerequisites.
Library           Process
Library           OperatingSystem
Library           SSHLibrary
Library           RequestsLibrary

*** Variables ***
${TEST_HOST}              localhost
${TEST_SSH_PORT}          22
${TEST_ADMIN_USER}        itas-admin
${SCRIPTS_DIR}            ${CURDIR}/../../../src/procedural
${DATA_DIR}               ${CURDIR}/../../data
${CONFIG_FILE}            ${DATA_DIR}/config.yaml
${ROSTER_FILE}            ${DATA_DIR}/roster.yaml
${TEACHER_ROSTER_FILE}    ${DATA_DIR}/teacher_roster.yaml
${GROUPS_FILE}            ${DATA_DIR}/groups.yaml
${GROUPS_UPDATE_FILE}     ${DATA_DIR}/groups_update.yaml
${DOMAIN}                 appdev.itas.ca

*** Keywords ***
Run Script
    [Documentation]    Runs a procedural script with the given arguments and returns the result object.
    [Arguments]    ${script_name}    @{extra_args}
    ${result} =    Run Process    python3    ${SCRIPTS_DIR}/${script_name}
    ...    --config    ${CONFIG_FILE}    @{extra_args}
    ...    stdout=True    stderr=True
    RETURN    ${result}

Script Should Succeed
    [Arguments]    ${script_name}    @{extra_args}
    ${result} =    Run Script    ${script_name}    @{extra_args}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}
    RETURN    ${result}

Shell Account Should Exist
    [Arguments]    ${username}
    ${result} =    Run Process    id    ${username}
    Should Be Equal As Integers    ${result.rc}    0    msg=Account ${username} does not exist

Shell Account Should Not Exist
    [Arguments]    ${username}
    ${result} =    Run Process    id    ${username}
    Should Not Be Equal As Integers    ${result.rc}    0    msg=Account ${username} still exists

Docker Network Should Exist
    [Arguments]    ${network_name}
    ${result} =    Run Process    docker    network    inspect    ${network_name}
    Should Be Equal As Integers    ${result.rc}    0    msg=Docker network ${network_name} not found

Docker Network Should Not Exist
    [Arguments]    ${network_name}
    ${result} =    Run Process    docker    network    inspect    ${network_name}
    Should Not Be Equal As Integers    ${result.rc}    0    msg=Docker network ${network_name} still exists

MySQL Database Should Exist
    [Arguments]    ${db_name}
    ${result} =    Run Process
    ...    mysql    -N    -e    SHOW DATABASES LIKE '${db_name}';
    ...    shell=True
    Should Contain    ${result.stdout}    ${db_name}

Static Site Should Be Reachable
    [Arguments]    ${username}
    ${response} =    GET    https://${DOMAIN}/~${username}/    expected_status=200

Container Route Should Be Reachable
    [Arguments]    ${username}    ${slot}
    ${response} =    GET    https://${DOMAIN}/~${username}/${slot}/    expected_status=any
    Should Not Be Equal As Integers    ${response.status_code}    502
