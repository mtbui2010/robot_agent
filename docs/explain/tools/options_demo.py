"""Real run for docs/explain/50_options.md: a fake option in a PRIVATE registry (the repo's options are not touched).

Run: PYTHONPATH=<worktree> python docs/explain/tools/options_demo.py
No ROS, no server, no network: only core/options (spec, registry, config, dispatch).
"""
from robot_agent.core.options.dispatch import Dispatcher
from robot_agent.core.options.registry import REGISTRY, Registry
from robot_agent.core.options.spec import Key, Option, OptionSpec


def show(title, value):
    """Print one labelled result line."""
    print(f"{title:<46} -> {value}")


class Shout(Option):
    """A fake option: upper-cases the plan steps (transform hook) and may veto a final answer (decide hook)."""

    def on_plan(self, steps, run):
        return [s.upper() for s in steps]                     # a new value: the next option gets this one

    def on_final(self, run):
        return {"done": "shout says stop"} if self.cfg["veto"] else None   # a value ends the chain; None = no opinion


class Tag(Option):
    """A second fake option, order 20: adds a marker to the plan (runs AFTER Shout, whose order is 10)."""

    def on_plan(self, steps, run):
        return steps + ["<tag>"]


SHOUT = OptionSpec(name="shout", order=10, enabled="enabled", hooks=("on_plan", "on_final"),
                   keys=(Key("enabled", "bool", False, aliases=("shout",)), Key("veto", "bool", False)),
                   doc="Fake: upper-case the plan.")
TAG = OptionSpec(name="tag", order=20, enabled="enabled", hooks=("on_plan",),
                 keys=(Key("enabled", "bool", False, aliases=("tag",)),), doc="Fake: add a tag step.")


def make_registry():
    """A registry with only the two fake options (no built-in layer, no entry points)."""
    reg = Registry(builtin=None, entry_points=None)
    reg.register(SHOUT, Shout)
    reg.register(TAG, Tag)
    return reg


def main():
    reg = make_registry()
    plan = ["go kitchen", "pick cup"]
    # 1. everything off: the dispatcher is neutral, the value comes back unchanged
    d = Dispatcher(None, {}, {}, None, registry=reg)
    show("1 both off: transform on_plan", d.transform("on_plan", plan, None))
    show("1 both off: decide on_final", d.decide("on_final", None))
    # 2. run option switches Shout on
    d = Dispatcher(None, {"shout": "1"}, {}, None, registry=reg)
    show("2 run option shout=1", d.transform("on_plan", plan, None))
    # 3. both on: order 10 then 20 (Tag sees Shout's output)
    d = Dispatcher(None, {"shout": "1", "tag": "yes"}, {}, None, registry=reg)
    show("3 both on, order 10 then 20", d.transform("on_plan", plan, None))
    # 4. a decide hook: first value wins
    d = Dispatcher(None, {"shout": "1", "shout.veto": "true"}, {}, None, registry=reg)
    show("4 decide on_final with veto", d.decide("on_final", None))
    # 5. the same switch from three places: run > env > manifest, per key
    manifest = {"options": {"shout": {"enabled": True}}}
    d = Dispatcher(None, {}, {}, manifest, registry=reg)
    show("5a manifest only", d.configs["shout"]["enabled"])
    d = Dispatcher(None, {}, {"ROBOT_AGENT_SHOUT": "0"}, manifest, registry=reg)
    show("5b env 0 beats manifest true", d.configs["shout"]["enabled"])
    d = Dispatcher(None, {"shout": "1"}, {"ROBOT_AGENT_SHOUT": "0"}, manifest, registry=reg)
    show("5c run 1 beats env 0", d.configs["shout"]["enabled"])
    # 6. mirror: the legacy names the loop's cfg shows
    show("6 mirror() of the loop cfg", d.mirror())
    # 7. wrong declarations are refused at registration, not at run time
    for label, make in (
        ("7a unknown hook name", lambda: OptionSpec(name="x", keys=(), hooks=("on_typo",))),
        ("7b hook declared, method missing", lambda: Registry(None, None).register(
            OptionSpec(name="y", keys=(), hooks=("on_final",)), Option)),
        ("7c two options with one key name", lambda: make_registry().register(
            OptionSpec(name="shout2", keys=(Key("enabled", aliases=("shout",)),)), Option)),
    ):
        try:
            make()
            show(label, "accepted (unexpected)")
        except ValueError as e:
            show(label, f"ValueError: {str(e)[:70]}")
    # 8. the real registry: how many options, what the first lines look like
    specs = REGISTRY.specs()
    show("8 real registry: options registered", len(specs))
    show("8 first three (order, name)", [(s.order, s.name) for s in specs[:3]])
    on = [s.name for s in specs if not s.enabled]
    show("8 options without an enabled key (always on)", on)


if __name__ == "__main__":
    main()
