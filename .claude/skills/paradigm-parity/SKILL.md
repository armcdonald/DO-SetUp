---
name: paradigm-parity
description: Use when adding, changing, or fixing provisioning logic in src/procedural/, src/oop/, or src/functional/, or when the user asks to "add a feature to all three paradigms," "keep the paradigms in sync," or "check paradigm parity." Ensures a behavior change made in one paradigm is correctly mirrored in every other paradigm that implements the same script, in that paradigm's own idiom, without the paradigms importing from each other.
user-invocable: true
---

# Paradigm Parity

This project implements the same six provisioning scripts three times, independently, on
purpose — see DESIGN.md and DECISIONS.md ("Why a shared `src/core/` package instead of
each paradigm importing from `src/procedural/`"). All three must produce **byte-for-byte
identical output for the same input**. That guarantee breaks silently unless every change
is deliberately propagated. This skill is the checklist for doing that correctly.

## The script × paradigm matrix

| Script | procedural | oop | functional |
|---|---|---|---|
| `provision_students.py` | yes | yes | no |
| `provision_teachers.py` | yes | yes | no |
| `provision_docker.py` | yes | yes | **yes** |
| `provision_mysql.py` | yes | yes | no |
| `deprovision.py` | yes | yes | no |
| `deprovision_groups.py` | yes | yes | no |

Only `provision_docker.py` exists in all three paradigms (functional is deliberately
scoped to that one script — advanced yr2 material, per DESIGN.md). Before propagating a
change, check this table for which paradigms actually implement the script you touched —
don't assume all three.

## Hard rule: no cross-paradigm imports

`src/procedural/`, `src/oop/`, `src/functional/` never import from one another. Anything
with exactly one correct behavior regardless of paradigm (identifier validation, SSH key
validation, config/roster schemas, fuzzy matching, username/password generation, the raw
PyMySQL/docker-py connection layers) lives in `src/core/` and all three paradigms import
*that*. If you're tempted to import one paradigm's helper from another, the fix is almost
always "does this belong in `src/core/` instead?" — not "import it anyway."

If the change is actually a `src/core/` bugfix (e.g. the identifier regex, SSH key
parsing, schema validation), it only needs to be made once — all three paradigms pick it
up automatically. Confirm that's really the case before treating it as three separate
changes.

## Propagating a business-logic change

When the change is paradigm-specific business logic (grant patterns, provisioning
orchestration, deploy-key generation, template rendering — not a `src/core/` fix), mirror
it into every paradigm listed for that script, translated into that paradigm's own idiom:

- **procedural** (`src/procedural/*.py`) — free functions, calling `src/procedural/common.py`
  / `mysql_client.py` / `docker_client.py`, which themselves re-export `src/core` in
  procedural's idiom.
- **oop** (`src/oop/classes/*.py`, thin entry points in `src/oop/*.py`) — a private method
  on the class that owns the resource (`Student._create_shell_account`,
  `MySQLAccount._grant_wildcard_privileges`, `Group._create_deploy_key`, ...). Find the
  class that owns the concept you're changing before adding a method — don't bolt it onto
  the wrong class.
- **functional** (`src/functional/provision_docker.py`, `docker_ops.py`, `mysql_ops.py`) —
  pure plan-building functions with I/O pushed to `apply_*` functions at the edges. Resist
  writing this one imperatively just because the procedural version already exists —
  the whole pedagogical point is that it's structurally different.

After mirroring the logic, verify the three still agree: same inputs (same roster/groups
fixture) should produce the same generated output (nginx blocks, usernames, grants,
instruction sheet content) across all paradigms that implement the script.

## Tests must mirror too, at each paradigm's own boundary

Per `tests/README.md`, **no paradigm's tests mock another paradigm's functions**:

- procedural: `@patch("src.procedural.provision_students.create_shell_account")`
- oop: `@patch.object(Student, "_create_shell_account")`
- functional: patch the names `provision_docker.py` imports into its own namespace from
  `docker_ops.py`/`mysql_ops.py`

When you add or change behavior in one paradigm, add or update the corresponding test in
that paradigm's own `tests/unit/<paradigm>/` file, mocking at that paradigm's own boundary
— not by copying another paradigm's mock target.

## Before reporting the change done

- [ ] Checked the matrix above for which paradigms implement this script
- [ ] Confirmed whether this is really a `src/core/` fix (one change) vs. paradigm-specific
      logic (needs mirroring)
- [ ] Mirrored the logic into every applicable paradigm, in that paradigm's idiom
- [ ] No new cross-paradigm import was introduced
- [ ] Updated/added tests in each touched paradigm's own `tests/unit/<paradigm>/` file
- [ ] Spot-checked that generated output (usernames, grants, nginx blocks, etc.) still
      matches across paradigms for the same input
