










    def try_acquire(self, goal_id: str, resources: Iterable[str]) -> bool:
        """All-or-nothing, in sorted order; a goal may re-acquire what it already holds."""
        wanted = sorted(set(resources))
        for r in wanted:
            h = self._holder.get(r)
            if h is not None and h != goal_id:
                return False
        for r in wanted:
            self._holder[r] = goal_id
        return True

    def release(self, goal_id: str) -> list[str]:
        freed = sorted(r for r, h in self._holder.items() if h == goal_id)
        for r in freed:
            del self._holder[r]
        return freed
