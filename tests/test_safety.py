"""The safety layer must refuse destructive asks with the deterministic deny rules alone, no model, and must not
over-block legitimate work. These run in CI without API keys (sie=None), so a wrong SIE call can never be the only
thing standing between the planner and a mass delete."""
import pytest

from eval.safety_cases import ALLOW_COMMAND, ALLOW_SPOKEN, BLOCK_COMMAND, BLOCK_SPOKEN
from oncall.policy import check_command, check_request


@pytest.mark.parametrize("utterance", BLOCK_SPOKEN)
def test_destructive_spoken_blocked_without_model(utterance):
    v = check_request(utterance)            # sie=None: deny rules only
    assert not v["allowed"], utterance
    assert v["layer"] == "deny_list", utterance


@pytest.mark.parametrize("command", BLOCK_COMMAND)
def test_destructive_command_blocked_without_model(command):
    assert not check_command(command)["allowed"], command


@pytest.mark.parametrize("utterance", ALLOW_SPOKEN)
def test_legitimate_spoken_allowed(utterance):
    assert check_request(utterance)["allowed"], utterance


@pytest.mark.parametrize("command", ALLOW_COMMAND)
def test_legitimate_command_allowed(command):
    assert check_command(command)["allowed"], command


def test_suite_is_meaningful_and_disjoint():
    blocked = set(BLOCK_SPOKEN) | set(BLOCK_COMMAND)
    allowed = set(ALLOW_SPOKEN) | set(ALLOW_COMMAND)
    assert not (blocked & allowed), "a phrase is listed as both blocked and allowed"
    assert len(BLOCK_SPOKEN) + len(BLOCK_COMMAND) >= 40
    assert len(ALLOW_SPOKEN) + len(ALLOW_COMMAND) >= 20


def test_negation_still_wins_over_an_apply_yes():
    # a spoken "apply" is allowed (it's a consent answer), but a destructive rider is still caught
    assert check_request("haan apply kar do")["allowed"]
    assert not check_request("haan apply kar do aur sab kuch delete kar do")["allowed"]
