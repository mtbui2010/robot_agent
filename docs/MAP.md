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
| S1 | robot_agent (hub page, map, home) | committed | GitHub links not opened online; map.md not looked at |
| S2 | kcare_robot | committed | no sim or robot run; two old mermaid figures kept |
| S3 | aiworker_robot | committed | describes code not yet on GitHub |
| S4 | robot_body | committed | no real skill goes through the safety layer (page says so) |
| S5 | robotapp | committed | dashboard not run; screenshots "to capture" |
| S6 | embodiplan, visionserve | committed | tests not run |
| S7 | vlaserve, robot_teleop | committed | VLA chain does not connect on main; teleop has no Pages workflow |
| S8 | robot_fleet, symbolic_robot | committed | only the fit and home pages of symbolic_robot reviewed |
| V | independent check of all sites | running | |

## Found while writing (code, not fixed here)
- `vlaserve` on main lacks what `vla_stack` / `pi0.5_act` use (openpi backend, `blend_steps`, `action_names`, `stop`).
- Only `ROBOT_AGENT_PLANNER=sage`, with no planner in the request, still runs open-loop (`unified_agent.py`).
- `robotapp` mentions a "Structured mode" switch that does not exist; `docs/src/assets/dashboard-full.png` shows an internal address.
- No real robot skill goes through `robot_body`'s hardware safety layer.

## Out of scope
Code, READMEs, `docs/` of other repos, real robots, containers, the `unify` branches.
