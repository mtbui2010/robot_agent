#!/bin/bash
# Rebuild every diagram: each tools/diagrams/<name>.json becomes an svg next to the page that shows it.
# Usage: bash tools/diagrams/build.sh   (run from anywhere)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$(dirname "$HERE")")"        # the framework_site folder
SITE="$ROOT/docs"   # the pages folder; svg paths below are relative to it
# newest installed make-doc-diagram script
SCRIPT="$(ls -d "$HOME"/.claude/plugins/cache/claude-kit/kit-dev/*/skills/make-doc-diagram/scripts/fixed_diagram.py | sort -V | tail -1)"

render() {  # render <spec name> <output svg path relative to the site>
  mkdir -p "$SITE/$(dirname "$2")"
  # standalone.py adds the namespace and the stylesheet, so the file works inside an image tag
  # a relative spec path: the svg aria-label then holds no absolute path of this machine
  (cd "$ROOT" && python3 "$SCRIPT" "tools/diagrams/$1.json" | python3 "$HERE/standalone.py" "$SCRIPT" > "$SITE/$2")
  echo "wrote $2"
}

# extra diagrams: each tools/diagrams/builds/*.txt holds lines "<spec name> <svg path relative to docs>"
for list in "$HERE"/builds/*.txt; do
  [ -e "$list" ] || continue
  while read -r name out; do
    [ -n "$name" ] && render "$name" "$out"
  done < "$list"
done

# big-picture figures: tools/diagrams/rich/<name>.json, drawn by rich_diagram.py (panels, loops, code checks)
# set RICH_CODE_ROOT to the folder that holds the repos to also check each block's `code` and `name` against the sources
RICH="$(dirname "$SCRIPT")/rich_diagram.py"
# an older installed plugin has no rich_diagram.py yet: use the claude-kit checkout instead
[ -f "$RICH" ] || RICH="$HOME/.claude/plugins/marketplaces/claude-kit/plugins/kit-dev/skills/make-doc-diagram/scripts/rich_diagram.py"
render_rich() {  # render_rich <spec name> <output svg path relative to the site>
  mkdir -p "$SITE/$(dirname "$2")"
  local check=()
  [ -n "$RICH_CODE_ROOT" ] && check=(--check-code "$RICH_CODE_ROOT")
  (cd "$ROOT" && python3 "$RICH" "tools/diagrams/rich/$1.json" "${check[@]}" > "$SITE/$2")
  echo "wrote $2"
}
render_rich brain-loop 30-robot_agent/img/brain-loop.svg
render_rich skill-to-hardware 60-demos/img/skill-to-hardware.svg

# start here, quick start
render four-layers 00-start-here/img/four-layers.svg
render qs-dashboard 10-quick-start/img/qs-dashboard.svg
render qs-fleet-run 10-quick-start/img/qs-fleet-run.svg
# robot_body
render body-backend-choice 20-robot_body/img/body-backend-choice.svg
render body-container 20-robot_body/img/body-container.svg
render body-fact 20-robot_body/img/body-fact.svg
render body-hardware-send 20-robot_body/img/body-hardware-send.svg
render body-overview 20-robot_body/img/body-overview.svg
render body-ports 20-robot_body/img/body-ports.svg
render profile-flow 20-robot_body/img/profile-flow.svg
render profile-load 20-robot_body/img/profile-load.svg
# robot_agent
render agent-layers 30-robot_agent/img/agent-layers.svg
render agent-loop-flow 30-robot_agent/img/agent-loop-flow.svg
render agent-option-flow 30-robot_agent/img/agent-option-flow.svg
render api-inject-flow 30-robot_agent/img/api-inject-flow.svg
render api-request-to-run 30-robot_agent/img/api-request-to-run.svg
render contract-classify 30-robot_agent/img/contract-classify.svg
render contract-from-legacy 30-robot_agent/img/contract-from-legacy.svg
render contract-recovery-flow 30-robot_agent/img/contract-recovery-flow.svg
render contract-recovery-ladder 30-robot_agent/img/contract-recovery-ladder.svg
render skill-result 30-robot_agent/img/skill-result.svg
# robot_fleet
render fleet-manager-outcome 40-robot_fleet/img/fleet-manager-outcome.svg
render fleet-manager-pass 40-robot_fleet/img/fleet-manager-pass.svg
render fleet-manager-plan 40-robot_fleet/img/fleet-manager-plan.svg
render fleet-manager-wiring 40-robot_fleet/img/fleet-manager-wiring.svg
render fleet-overview 40-robot_fleet/img/fleet-overview.svg
render fleet-spoke 40-robot_fleet/img/fleet-spoke.svg
render fleet-task-flow 40-robot_fleet/img/fleet-task-flow.svg
render fleet-yaml-load 40-robot_fleet/img/fleet-yaml-load.svg
# robotapp
render app-estop-trace 50-robotapp/img/app-estop-trace.svg
render app-gen-types 50-robotapp/img/app-gen-types.svg
render app-overview 50-robotapp/img/app-overview.svg
# demos
render demo-aiworker-modes 60-demos/img/demo-aiworker-modes.svg
render demo-fleet-overview 60-demos/img/demo-fleet-overview.svg
render demo-fleet-robots 60-demos/img/demo-fleet-robots.svg
