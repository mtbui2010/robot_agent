"""A world write made while the pack's effect hook runs (operator PUT /agent/world, a reconcile) is never lost."""

import pytest

from robot_agent.core.hook_effect import run_effect_hook
from robot_agent.core.planning.base import WorldState


def operator_edit(world, **edit):
    """What PUT /agent/world does."""
    world.update_from_dict(edit)
    world.mark_edited(edit.keys(), 'operator')


@pytest.mark.parametrize('held', [None, 'mug'])
def test_an_unanswered_step_keeps_what_was_written_during_its_hook(held):
    world = WorldState(holding=held)

    def hook(seen, skill, params, result, node):
        seen.found = 'cup'
        operator_edit(world, arrived='kitchen', opened=['drawer'])

    run_effect_hook(hook, world, 'find', 'cup', None, None)
    assert (world.arrived, world.opened, world.found, world.holding) == ('kitchen', {'drawer'}, None, held)


@pytest.mark.parametrize('held, written', [('mug', None), ('mug', 'bowl'), (None, 'bowl'), (None, None)])
def test_an_unanswered_step_never_overwrites_a_hand_written_during_its_hook(held, written):
    world = WorldState(holding=held)

    def hook(seen, skill, params, result, node):
        operator_edit(world, holding=written)
        seen.holding = 'cup'

    run_effect_hook(hook, world, 'pick', 'cup', None, None)
    assert world.holding == written and world.provenance_of('holding')['source'] == 'operator'


def test_an_unanswered_step_leaves_no_attribute_the_hook_added():
    world = WorldState()

    def hook(seen, skill, params, result, node):
        seen.scratch_note = 'x'
        raise RuntimeError('boom')

    with pytest.raises(RuntimeError):
        run_effect_hook(hook, world, 'find', 'cup', None, None)
    assert not hasattr(world, 'scratch_note')


def test_a_hook_that_raised_after_filling_an_empty_hand_leaves_it_full():
    world = WorldState()

    def hook(seen, skill, params, result, node):
        seen.holding = 'cup'
        raise RuntimeError('boom')

    with pytest.raises(RuntimeError):
        run_effect_hook(hook, world, 'pick', 'cup', None, None)
    assert world.holding == 'cup'


def test_a_failed_group_does_not_refill_a_hand_the_operator_emptied_during_its_hook():
    world = WorldState(holding='mug')

    def hook(seen, skill, params, result, node):
        operator_edit(world, holding=None)

    run_effect_hook(hook, world, 'place', 'shelf', {'isdone': False, 'rets': [{'isdone': True}]}, None, group=True)
    assert world.holding is None


def test_a_failed_group_keeps_the_hand_when_the_operator_edit_did_not_empty_it():
    world = WorldState(holding='mug', holding_since=1.0)

    def hook(seen, skill, params, result, node):
        operator_edit(seen, holding_since=5.0)          # touches the hand's record, does not empty it
        seen.holding = None                             # the skill releases

    run_effect_hook(hook, world, 'place', 'shelf', {'isdone': False, 'rets': [{'isdone': True}]}, None, group=True)
    assert world.holding == 'mug'
