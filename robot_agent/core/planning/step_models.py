"""Which client a step of the loop talks to, with the AI role cards (docs/ai_cards.md "Names").

Order: a model named by a run option, ``$ROBOT_AGENT_<KEY>`` or the manifest's ``planner.<key>``; else the step's own
card; else the ``llm`` card, as without cards."""
from __future__ import annotations


def step_llm(dm, step: str):
    """``ai_cards.step_llm``, imported when first asked: the loop must import without the HTTP stack."""
    from ..ai_cards import step_llm as card_step_llm
    return card_step_llm(dm, step)


def card_llm(loop, step: str):
    """The client of the step's own card, None when there is none (or the loop has no cards at all)."""
    return step_llm(getattr(loop, "dm", None), step)


def _named(cfg: dict, key: str, lang) -> str:
    """The model that ``<key>_lang[lang]`` or ``<key>`` names for this language, else ""."""
    per_language = cfg.get(f"{key}_lang") or {}
    return str(per_language.get(str(lang or "en").strip().lower()[:2]) or cfg.get(key) or "").strip()


def understand_llm(loop, lang):
    """The ``understand`` card, unless a model is named for the run (which then wins, also when it is the planner's)."""
    return None if _named(loop.cfg or {}, "understand_model", lang) else card_llm(loop, "understand")


def dialog_llm(loop, lang):
    return None if _named(loop.cfg or {}, "dialog_model", lang) else card_llm(loop, "dialog")


def direct_cfg(llm_cfg, **changes) -> dict:
    """The LLM config of a model named outside the cards. A card's config (``name: pool``) always answers with the
    card's own models, so it becomes a plain client of the same server."""
    cfg = dict(llm_cfg or {})
    if cfg.pop("card", None) and cfg.get("name") == "pool":
        cfg["name"] = "llama"                      # the server a planner config carries is an Ollama one
        cfg.pop("connection", None)
    return dict(cfg, **changes)


def plan_cfg(agent, llm_cfg: dict) -> dict:
    """The planner's LLM config for this run: the ``plan`` card's first answering line, else *llm_cfg*."""
    if step_llm(getattr(agent, "device_manager", None), "plan") is None or not hasattr(agent, "effective_llm_cfg"):
        return llm_cfg
    return agent.effective_llm_cfg("plan")


__all__ = ["card_llm", "understand_llm", "dialog_llm", "direct_cfg", "plan_cfg"]
