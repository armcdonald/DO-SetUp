---
name: docs-sync
description: Use after changing script behavior, CLI flags, config/roster schema keys, provisioning workflow steps, or infra/compose setup — to check which of this project's cross-referencing docs (README, DESIGN, DECISIONS, ADMIN-GUIDE, ADMIN-CHECKLIST, PROJECT-TASKLIST, infra/README, tests/README) now describe stale behavior. Also use when the user asks "did I update the docs" or "what needs to change in the docs for this."
user-invocable: true
---

# Keeping the Doc Suite in Sync

This project documents itself across eight files that deliberately cross-reference each
other rather than duplicate content. A change to actual behavior almost always needs to
land in more than one of them, at different altitudes. This skill maps *which* doc owns
*what*, so a change doesn't get recorded in one place while the others silently go stale.

## Who owns what

- **README.md** — project intent, who it's for, one-paragraph how-it-works. Rarely
  changes; only touch it if the change affects what the project *is*, not how a script
  works internally.
- **DESIGN.md** — the technical spec: infra choices, account/MySQL/networking design,
  every script's flags and behavior per mode, YAML file formats. This is the source of
  truth for **script signatures and behavior** — if you add/rename a CLI flag, add a mode,
  or change what a script does, this is the first doc to update.
- **DECISIONS.md** — *why*, not *what*. Only touch this when the change reflects a new or
  revised rationale (a new security rule, a new infra tradeoff) — not for routine flag
  additions that don't change the reasoning behind an existing decision.
- **ADMIN-GUIDE.md** — the step-by-step runbook, written as literal commands an SA runs
  over SSH. If a script's flags, defaults, or required manual steps changed, the exact
  command blocks here need to match reality — an SA will copy-paste these verbatim.
- **ADMIN-CHECKLIST.md** — the checkbox-only companion to ADMIN-GUIDE.md. If a step was
  added/removed/reordered in the guide, the corresponding checkbox line changes too. Keep
  these two in lockstep; a step in one without the other is a bug.
- **PROJECT-TASKLIST.md** — build-order status (`[x]`/`[ ]`) against DESIGN.md. When work
  described here is completed, flip the checkbox and update the surrounding prose (e.g.
  the sandbox-limitation note, paradigm completion status) — don't leave finished work
  marked `[ ]` or vice versa.
- **infra/README.md** — the compose stack: what's in `infra/`, proxy tier choice, image
  pins, "Known manual steps." Update when compose files, image versions, or the two
  documented manual steps (network connect, nginx block apply) change.
- **tests/README.md** — test layout, what's mocked where, sandbox dependency limitations,
  fixture descriptions. Update when tests/fixtures are added or the sandbox limitation
  itself changes (e.g. `uv.lock` gets generated somewhere with network access).

## Propagation patterns worth checking explicitly

- **New/changed CLI flag or script mode** → DESIGN.md (spec) + ADMIN-GUIDE.md (command
  examples) + ADMIN-CHECKLIST.md if it changes a checklist step.
- **New/changed config key** → DESIGN.md (`config.yaml` key list references
  `src/core/config_schema.py` — confirm the list there still matches) + ADMIN-GUIDE.md
  step 6 (one-time setup) if it's something an SA must fill in.
- **New manual infra step, or automating away an existing one** → infra/README.md "Known
  manual steps" + ADMIN-GUIDE.md's corresponding numbered step + ADMIN-CHECKLIST.md.
- **Image version bump in `infra/*.yml`** → infra/README.md "Image versions are pinned,
  deliberately" (the current-pins list at the bottom).
- **New security rule or changed rationale** → DECISIONS.md, and cross-check
  [[security-invariants]] still reflects it accurately.
- **Paradigm/script matrix change** (a script gains/loses a paradigm implementation) →
  DESIGN.md "Script delivery — three paradigms" + PROJECT-TASKLIST.md + cross-check
  [[paradigm-parity]]'s matrix table still matches.
- **New test layer, fixture, or resolved sandbox limitation** → tests/README.md +
  PROJECT-TASKLIST.md §1/§4 if it resolves a listed blocker.

## Before reporting a change done

- [ ] Identified every doc in the list above whose described behavior the change affects
- [ ] Updated each one at the altitude it owns (spec vs. rationale vs. runbook vs.
      checklist vs. status) rather than copying the same paragraph everywhere
- [ ] ADMIN-GUIDE.md and ADMIN-CHECKLIST.md still describe the same steps in the same
      order, if either was touched
- [ ] PROJECT-TASKLIST.md checkboxes still reflect actual status
- [ ] Didn't invent new cross-references — only update what the change actually affects
