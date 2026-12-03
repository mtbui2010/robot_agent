# MAP: websites show the framework as a human body (2026-12-03)

## Destination
Eleven websites tell one story: which part of the body each repo is, and the two ways to command the robot. Checked by:
`mkdocs build --strict` per site, the shared figures seen in a headless browser, one independent verifier run.

## Decisions (defaults used because the owner went to sleep; change any of them)
| id | question | default used |
|---|---|---|
| Q1 | What is the "step by step" mode? | A person picks each skill; the other mode is reason, act, observe, correct. |
| Q2 | Language of the sites | English, as today. |
| Q3 | Which sites | The 11 repos with a website; `kcare_sim` is left untouched (no longer in the framework). |
| Q4 | Cameras and sensors | A separate "Eyes" part; "Senses and voice" is for talking with people. |
| Q5 | Parts the owner did not name | teleop = learning by hand, fleet = many bodies, sim and symbolic_robot = practice room. |
| Q6 | Unmerged work (`unify`, MiR repos, robot card) | Not described; sites follow `main`. |
| Q7 | Main page | New `website/docs/start/body.md` on the robot_agent site; the old map stays as the technical map. |
| Q8 | Merge into main | No. Branches `body-site` wait for the owner. |
| Q9 | Push (publishes the sites) | No. Needs the owner's word. |
| Q10 | Code changes | None; only `website/` (and this map). |

## Shared pieces
- Figures: `website/tools/body_figures.py` (this repo); other sites paste its output.
- Anchors on the hub page: senses, brain, nerves, understanding, body, eyes, skills, vla, learning, practice, fleet,
  modes, mode-step, mode-auto.

## Work (one agent per row, branch `body-site` in each repo)
| id | repos | state | result, not verified |
|---|---|---|---|
| S1 | robot_agent (hub page, map, home) | running | |
| S2 | kcare_robot | running | |
| S3 | aiworker_robot | running | |
| S4 | robot_body | running | |
| S5 | robotapp | running | |
| S6 | embodiplan, visionserve | running | |
| S7 | vlaserve, robot_teleop | running | |
| S8 | robot_fleet, symbolic_robot | running | |
| V | independent check of all sites | blocked by S1-S8 | |

## Out of scope
Code, READMEs, `docs/` of other repos, real robots, containers, the `unify` branches.
