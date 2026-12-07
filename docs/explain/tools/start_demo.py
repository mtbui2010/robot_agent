"""Count the imports between the layers of robot_agent, with the rules of tools/lint_arch.py (read only).

Usage: python docs/explain/tools/start_demo.py
No ROS, server or network: it only parses the source files with `ast` (through lint_arch's own helpers).
"""
import importlib.util
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # this repo
spec = importlib.util.spec_from_file_location("lint_arch", ROOT / "tools" / "lint_arch.py")
lint = importlib.util.module_from_spec(spec)
sys.modules["lint_arch"] = lint  # dataclass-free module, but keep the usual registration
spec.loader.exec_module(lint)  # load the real linter, do not copy its rules

rules = lint.load_rules()  # the layer table and the may_import table
files = list(lint.py_files(str(ROOT)))  # (relative path, dotted module) of every module
known = {mod for _rel, mod in files}  # lets `from . import x` resolve to the module x

pairs = Counter()  # (my layer, imported layer) -> number of import lines
modules = Counter()  # layer -> number of modules
for rel, mod in files:
    mine = lint.layer_of(mod, rules)
    modules[mine] += 1
    for target, _private in lint.imports_of(str(ROOT), rel, mod, known):
        pairs[(mine, lint.layer_of(target, rules))] += 1  # None = outside the layers (stdlib, other packages)

layers = list(rules["layers"])
print("modules per layer:", {k: modules[k] for k in layers})
print(f"{'from \\ imports':<10}" + "".join(f"{x:>9}" for x in layers + ["outside"]))
for a in layers:
    row = [pairs[(a, b)] for b in layers] + [pairs[(a, None)]]
    print(f"{a:<10}" + "".join(f"{n:>9}" for n in row))

print("\nrule check (an import to a layer that is not in may_import):")
bad = 0
for (a, b), n in sorted(pairs.items(), key=lambda kv: str(kv[0])):
    if a and b and a != b and b not in rules["may_import"].get(a, []):
        print(f"  {a} -> {b}: {n}")
        bad += n
print("  total outside the rules:", bad)
# how many files are in the options layer's own __init__ (the registry lists them: same family, allowed)
init_lines = sum(n for (a, b), n in pairs.items() if a == b == "options")
print("option -> option import lines:", init_lines, "(all inside one family, e.g. the package __init__; lint allows a family)")
found = lint.check_layers(str(ROOT), rules)  # the linter's own findings, all kinds, before the baseline is applied
kinds = Counter(key.split(":")[0] for key in found)
print("lint_arch check_layers findings by kind:", dict(kinds), "| in the baseline file:", len(lint.load_baseline()["layers"]))
