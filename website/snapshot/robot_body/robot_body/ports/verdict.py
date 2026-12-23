




































































































































































def verdict_line(word, robot, mode, spec, run_log):
    """`RUNNING robot mode: API ..., ..., ROS ..., log ..., stop: ...`."""
    parts = ["API " + spec["api"]] if spec.get("api") else []  # the API first
    # then the other ports
    parts += spec["also"]
    if spec.get("note"):
        parts.append(spec["note"])
    ros = ros_word(spec)  # asked once: the command may be slow
    if ros:  # only a robot that declares ROS says anything about it
        parts.append(ros)
    parts.append("log " + spec.get("log", run_log))  # the server log, else the run log
    if spec.get("stop"):
        parts.append("stop: " + spec["stop"])
    return "%s %s %s: %s" % (word, robot, mode, ", ".join(parts))


















































    def failed(self, reason, spec, launched=False, extra=""):
        """Print the FAILED line."""
        # only a started server has a log worth reading
        server_log = spec.get("log") if launched else None
        self.say("FAILED %s %s: %s, log %s%s%s" % (
            spec.get("robot", self.args.robot), spec.get("mode", self.args.mode), reason,
            self.args.log, ", server log " + server_log if server_log else "", extra))








































    def finish(self, announced):
        """The verdict after the command ended; returns the exit code."""
        code, spec = self.relay.process.returncode, self.spec()  # how the command ended
        reason = failure_reason(self.relay.text(), code)
        # a stop on purpose is not a RUNNING either
        if self.interrupted:
            self.failed("stopped by the user (Ctrl-C or a signal)", spec)
            return code if code > 0 else 130
        if announced:  # a foreground server that has now ended
            self.failed("the server ended (exit %d): %s" % (code, reason), spec)
            return code if code > 0 else 1
        if code != 0:  # an earlier step or the start itself failed
            self.failed(reason, spec)
            return code if code > 0 else 1
        # the commands returned: now check what they claim
        timeout = self.timeout(spec)
        if "after" in spec:  # a foreground server that has returned has little left to wait for
            timeout = min(timeout, FOREGROUND_GONE_TIMEOUT)
        state, detail = wait_ready(spec["check"], timeout, lambda: self.interrupted)
        if self.interrupted:
            self.failed(detail or "stopped by the user", spec, launched=True)
            return 130
        if state == "failed":
            self.failed(detail, spec, launched=True)
            return 1
        self.good("RUNNING" if state == "ready" else "FINISHED", spec)
        return 0
