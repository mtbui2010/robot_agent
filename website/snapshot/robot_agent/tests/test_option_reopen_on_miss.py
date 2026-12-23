







































def test_registered_and_off_by_default_the_partial_open_is_a_miss(make_assist, env):
    assert "reopen_on_miss" in ASSIST_OPTIONS
    robot, loop, evs = go(make_assist, env)
    assert not lab(loop) and robot.obj["mug"] != DT


def test_on_the_container_is_closed_and_opened_again_and_the_mug_is_found(make_assist, env):
    robot, loop, evs = go(make_assist, env, reopen_on_miss="1")
    assert [e["container"] for e in lab(loop)] == [DR]
    assert robot.obj["mug"] == DT and done(evs)["status"] == "success", done(evs)


def test_on_but_the_pack_declares_nothing_does_nothing(make_assist, env):
    robot, loop, evs = go(make_assist, env, data=False, reopen_on_miss="1")
    assert not lab(loop) and robot.obj["mug"] != DT


def test_once_per_container_when_the_mug_is_really_not_there(make_assist, env):
    robot, loop, evs = go(make_assist, env, where="nowhere", reopen_on_miss="1")
    assert len(lab(loop)) == 1                                  # the second miss is a miss: no third Open
