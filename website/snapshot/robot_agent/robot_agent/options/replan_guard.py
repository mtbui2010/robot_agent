
















* ``release_dedupe`` (hook ``on_plan``): a release the action model refuses with an empty hand that repeats the plan's last release (same action, same
  place, nothing taken since) is dropped. A release is a step that emptied the hand in the replay; no action name is in the code.




























    hooks=("on_planner_kwargs", "on_goal_replan", "on_replan_findings", "on_plan"),






class ReplanGuard(Option):
    def on_planner_kwargs(self, kwargs):
        """The planner's constructor keys plus ``replan_block_fix``; None when that part is off."""
        return {**kwargs, "replan_block_fix": True} if self.cfg.get("block_fix") else None
