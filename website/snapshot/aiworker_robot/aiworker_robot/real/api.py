


Safety, in the order a command meets it:
  - the service starts DISARMED; `arm()` is the one way to allow motion, `disarm()` / `stop()` / `estop()` end it;
  - a command is refused while disarmed or e-stopped; limits are the profile's; a step is clipped (plan.py);
  - the watchdog (a thread, and every running move) disarms and cancels when the joint state is stale (> stale_s) or
    the link is down; nothing re-arms by itself, and the e-stop latch is never cleared except by `clear_estop()`;
