# ADR-0001: The body is its own repo and never imports the brain

**Decision:** `robot_body` owns the robot body, and it must never import `robot_agent` (the brain). The brain commands; the body checks and moves.

**Status:** accepted, checked by a lint test. **Date:** 2026-12-02 (first commits of `robot_body`), design note 2026-12-03. **Repos:** `robot_body`, `robot_agent`, robot repos such as `aiworker_robot`.

![The brain commands, the body never imports it](img/adr1-body-brain.svg)

*Real example: `aiworker_robot` (robot repo) holds the skills and profile and wires the brain to the body. Orange block: what the lint test refuses.*

| Part | In short |
|---|---|
| **Context** | Each robot repo ran its own copy of the same job: "three separate run paths for the same job" (`robot_body/docs/uniform_behaviour_proposal.md:34`).<br>Over-limit commands were clipped in one place and refused in another (line 23). |
| **Decision** | One repo, `robot_body`, owns the profile, backends (sim and real), safety layer, ports and run conventions.<br>The body "knows nothing about the brain" (`robot_body/CLAUDE.md:21`, `:31`).<br>Robot repos keep their own skills, config and profile (`CLAUDE.md:14-16`).<br>Judgment ("is this a success?") sits in one common API, not in each backend (`uniform_behaviour_proposal.md:49-50`). |
| **Consequences** | A lint test fails if any file of `robot_body/` imports `robot_agent` (`robot_body/tests/test_lint.py:14`, `:77`).<br>`robot_body` needs only stdlib and pyyaml (`CLAUDE.md:4`).<br>The failure-code list is written out again in `unified/result.py:11` (a copy, not an import). A robot repo depends on both and wires them. |
| **Alternatives** | Judgment inside each backend: the state before, listed as the problem (`uniform_behaviour_proposal.md:23`, `:34`).<br>Body as a package inside `robot_agent`: **the repository states the rule but not the reason** for a separate repo. It is not in `CLAUDE.md`, `README.md` or the design note. Marked gap. |

??? note "Details: how old is the design note?"
    The note's status line says "proposal, not coded" and that nothing was run (`uniform_behaviour_proposal.md:3`). It is written in Vietnamese. The page `robot_body/docs/contract.md:14` says the design is now implemented, proven only on a fake driver and small MuJoCo models, not on a real robot.

??? note "Details: the copied failure codes"
    `robot_body/robot_body/unified/result.py:10` says "the brain's existing failure codes, then the two new ones", and line 11 starts the tuple `CODES`. The two repos must agree on names without sharing code. Read from code.

## Evidence

| What | Where |
|---|---|
| Roles and the "no import" rule | `robot_body/CLAUDE.md:14-16`, `:21`, `:31` |
| Who owns what | `robot_body/docs/hardware.md:9-14` (the real transport lives in the robot repo) |
| Problem and target design | `robot_body/docs/uniform_behaviour_proposal.md:3`, `:23`, `:34`, `:49-50` |
| Enforcement | `robot_body/tests/test_lint.py:14`, `:77` |
| Birth of the repo | commits `d4ce8ba`, `89f9580` in `robot_body` (2026-12-02; `robot_base` renamed to `robot_body`) |

Next: [ADR-0002](adr-0002-contract-imports-nothing.md). Back to the [index](index.md).
