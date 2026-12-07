"""Which config groups robot code reads by name (docs/common_config.md, "Protected groups").

A leaf module: no ROS, no FastAPI. Code that reads a group by name declares it once, when its module loads:
the skills' ``_ConfigProxy('NAME')`` and an import of a core proxy do it themselves, a core module calls
``declare_reader``. The common config layer protects exactly these groups (plus the required ones and the AI cards).
"""

READERS: dict = {}                          # group name -> who reads it (a short note for the docs and the logs)


def declare_reader(name: str, who: str = '') -> None:
    """Record that code reads config group *name* by name (the first note given is kept)."""
    READERS.setdefault(name, who)


def reader_names() -> set:
    """The group names some code declared it reads."""
    return set(READERS)
