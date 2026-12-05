"""``GET /robot/live-pose``: where the base is now, in which map, and how fast it drives (docs/live_pose.md).

Read-only: it moves nothing, starts nothing, and is not held by a hanging hook (``core/live_pose.py``). A robot whose adapter
has no ``live_pose`` hook (or no loadable manifest) answers ``{supported: false}``.
"""

from fastapi import APIRouter

from ..core import live_pose
from ..core.planning.robot import robot_for
from ..state import current

router = APIRouter()


@router.get('/robot/live-pose')
def get_live_pose():
    st = current()
    view = robot_for(st.robot_pkg)
    node = getattr(getattr(st, 'dm', None), '_ros_node', None)
    answer = live_pose.read(getattr(view, 'adapter', None), node)
    if answer.get('ok'):                      # the active site, whose ENV holds the place coordinates
        answer['site'] = str(getattr(st, 'location', '') or '')
    return answer
