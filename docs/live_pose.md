# Live pose: where the base is now (`GET /robot/live-pose`)

Read-only. It moves nothing and starts nothing. A fleet manager uses it to estimate driving time.

## The hook (optional, on the robot's adapter)

`live_pose(node) -> dict`. It must only report what the robot already reads: no motion, no localisation request.

| key | meaning | needed |
|---|---|---|
| `x`, `y` | base position in metres, in the map of the ENV places' `loc` | yes (`{}` when unknown) |
| `ts` or `age_s` | when it was read (robot clock), or how old it is | give the true one |
| `map_id` | the map `x`, `y` are in | for a caller that checks the map |
| `site_map_id` | the map the ACTIVE site's ENV places were saved in | same |
| `yaw_deg` | heading, degrees | no |
| `speed_mps` | the speed the base travels at when it drives (a standing robot still has one; not the momentary velocity) | no |
| `speed_source` | `sourced` or `assumed` (default `assumed`) | with `speed_mps` |

Never fill a key with a guess: leave it out. A robot that cannot tell one map from another gives no `map_id`.

## The answer

```json
{"supported": true, "ok": true, "x": 1.5, "y": -2.0, "age_s": 0.2, "map_id": "m1", "site_map_id": "m1",
 "speed_mps": 0.4, "speed_source": "assumed", "site": "default"}
```

| case | answer (always HTTP 200) |
|---|---|
| no hook, or the manifest cannot be loaded | `{"supported": false}` |
| no position, hook raised, hook late or still busy | `{"supported": true, "ok": false, "why": "..."}` |
| a reading | as above; `site` is the active site |

`age_s` is computed on the robot, so clocks of two machines are never compared. The core does not judge staleness or
maps: the caller decides. The hook has 1 s (`core/live_pose.py`); while a call hangs, no second one is started.
`GET /robot/manifest` does not change.
