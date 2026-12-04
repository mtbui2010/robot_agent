# MAP: AI role cards (owner approved all 22 defaults, 2026-12-04)

Contract: [ai_cards.md](ai_cards.md). Replaces `SERVER_CONFIGS` of [MAP.md](MAP.md).

## Decisions

1. Repos: `robot_agent`, `robotapp`, `aiworker_robot`, `mir_robot`. `kcare_robot` and `embodiplan` are not edited.
2. Old connection ids keep working; kcare's tests must not break.
3. Several LLM connections: the active one is line 1, the others become disabled lines.
4. A saved `SERVER_CONFIGS` becomes cards; the group is removed.
5. The "active LLM" selector goes; line order is the choice.
6. Step cards: understand, translate, plan, verify, dialog, repair; without one, `llm`.
7. Env / manifest model overrides still win and are shown. 8. Per-language models unchanged.
9. Advanced line settings: num_ctx, keep_alive, timeout, think. 10. Cloud lines store the key's variable name only.
11. Model lists for Ollama and visionserve; typed for speech and cloud; vlaserve shows loaded ones.
12. aiworker and mir declare `llm` (`qwen3-vl:8b-instruct`), `stt` (`faster-whisper-large-v3-turbo`), `detector`
    (`grounded-sam`), all on this machine; no `policy` card yet. 13. Text-to-speech is out.
14. Next line on unreachable / timeout / server error; line 1 retried after 60 s. 15. Planner: line chosen per run.
16. Warm-up: line 1 of each card; a box for the reserves. 17. A reserve detector uses the same thresholds; the card
    is yellow and the result names the model.
18. Done when: cards are added / edited / deleted on the dashboard without JSON; `llm` cannot be deleted; with line 1
    disabled `find` uses line 2 and the card is yellow; screenshots.
19. Dashboard text in English. 20. Live check on the running AI servers, no download, own sim and dashboard on free
    ports. 21. A test red on `main` may be merged when shown red the same way. 22. Existing tests may change where
    behaviour changes (listed); green means merge into local `main`; no push.

## Decisions after review (2026-12-04, coordinator)

23. Cards are opt-in: only a robot that declares `AI_CARDS`; every other robot behaves as before, and nothing of its
    locations is rewritten (kcare's tracked `connections.json` never).
24. The migration of old connections runs once per location; it moves only the connection in use.

## Decisions after the live check (2026-12-04, owner)

25. A cloud key can be pasted in a card (write-only `api_key`, shown as `****`), stored in the location's `.env`
    ([contract "Cloud keys"](ai_cards.md#cloud-keys)).
26. `last_sec` is set by a real call or load only; the planner's own calls are recorded on its card line.

## Streams

| Stream | Repo / worktree | Owns |
|---|---|---|
| core | `robot_agent_wt_ai-cards` | contract, migration, `ai()`, API, warm-up, docs |
| dashboard | `robotapp_wt_ai-cards` | AI cards section of the Connections panel |
| robots | `aiworker_robot_wt_ai-cards`, `mir_robot_wt_ai-cards` | `AI_CARDS`, `find` via `ai("detector")` |
| integration | all | live check, screenshots, verifier, reviewer (core), merge |
