"""Saving a bank, loading it elsewhere, and rejecting bad arguments."""

import json
import os
import subprocess
import sys
from datetime import datetime

import pytest
from helpers_opinions import (
    BANK,
    NOW,
    PYTHON_IS_BEST,
    believe,
    extracted,
    loaded_snapshot,
    make_memory,
    make_model,
    make_profile,
    make_store,
    observed,
    snapshot,
    talk,
)

LOAD = "import json, sys, helpers_opinions as h; print(json.dumps(h.loaded_snapshot(sys.argv[1])))"


def _save_lived_in_bank(path):
    """Save a bank with facts, an opinion and an observation. Returns what it answers."""
    from hindsight_memory.store.bank_files import save_bank

    talks = {
        "hello": [
            extracted("Alice works at Google in Zurich", "Alice", "Google"),
            extracted("Alice moved from Oslo", "Alice", "Oslo"),
            extracted("I helped Alice pick a language", "Alice", fact_type="assistant"),
        ]
    }
    store = make_store()
    with make_memory(make_model(talks, observe=observed("Alice is an engineer")), store, skepticism=5) as memory:
        memory.retain(BANK, talk("hello"))
        assert memory.wait_for_observations(30.0)
        believe(store, PYTHON_IS_BEST, 0.7, "Python")
    save_bank(store, BANK, path)
    return snapshot(store)


def test_loaded_bank_answers_like_the_saved_one(tmp_path):
    """form:library "the loaded object gives identical results on the same inputs"."""
    path = tmp_path / "bank.saved"
    before = _save_lived_in_bank(path)
    assert before["opinions"] == [[PYTHON_IS_BEST, pytest.approx(0.7), NOW.isoformat()]]
    assert before["profile"]["disposition"]["skepticism"] == 5
    assert all(before["recalled"].values())
    assert loaded_snapshot(str(path)) == before


def test_bank_without_facts_survives(tmp_path):
    """form:library "can be saved to a file and loaded back" with only a profile in it."""
    from hindsight_memory.store.bank_files import load_bank, save_bank
    from hindsight_memory.store.in_process import InProcessMemoryStore

    path = tmp_path / "bank.saved"
    source, target = make_store(), InProcessMemoryStore()
    assert save_bank(source, BANK, path) == load_bank(target, BANK, path)
    assert target.get_profile(BANK) == make_profile()
    assert target.list_page(BANK, "", 10) == []


def test_loaded_bank_keeps_learning(tmp_path):
    """form:library "saved to a file and loaded back": the next evidence moves the loaded opinion."""
    from helpers_opinions import judged

    from hindsight_memory.store.bank_files import load_bank
    from hindsight_memory.store.in_process import InProcessMemoryStore

    path = tmp_path / "bank.saved"
    _save_lived_in_bank(path)
    store = InProcessMemoryStore()
    load_bank(store, BANK, path)
    model = make_model({"news": [extracted("Python has a large ecosystem", "Python")]}, assess=judged("reinforce"))
    with make_memory(model, store) as memory:
        memory.retain(BANK, talk("news"))
        assert [one.confidence for one in memory.list_opinions(BANK)] == [pytest.approx(0.85)]


def test_bank_loads_in_a_new_process(tmp_path):
    """form:library "loaded and used in a separate, freshly started Python process"."""
    path = tmp_path / "bank.saved"
    before = _save_lived_in_bank(path)
    out = subprocess.run(
        [sys.executable, "-c", LOAD, str(path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
        env=os.environ | {"PYTHONPATH": os.pathsep.join(filter(None, sys.path)), "PYTHONHASHSEED": "123"},
    )
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == json.loads(json.dumps(before))


@pytest.mark.parametrize(
    ("method", "changes", "named"),
    [
        ("retain", {"bank_id": 3}, "bank_id"),
        ("retain", {"bank_id": ""}, "bank_id"),
        ("retain", {"conversation": "hello"}, "conversation"),
        ("retain", {"background": 3}, "background"),
        ("recall", {"bank_id": None}, "bank_id"),
        ("recall", {"query": 3}, "query"),
        ("recall", {"query": ""}, "query"),
        ("recall", {"token_budget": 0}, "token_budget"),
        ("recall", {"token_budget": -5}, "token_budget"),
        ("recall", {"token_budget": 1.5}, "token_budget"),
        ("recall", {"token_budget": float("nan")}, "token_budget"),
        ("recall", {"token_budget": "10"}, "token_budget"),
        ("recall", {"options": "fast"}, "options"),
        ("reflect", {"bank_id": 3}, "bank_id"),
        ("reflect", {"query": None}, "query"),
        ("reflect", {"token_budget": 0}, "token_budget"),
        ("reflect", {"options": "fast"}, "options"),
        ("set_profile", {"bank_id": 3}, "bank_id"),
        ("set_profile", {"profile": "kind"}, "profile"),
        ("get_profile", {"bank_id": 3}, "bank_id"),
        ("list_opinions", {"bank_id": 3}, "bank_id"),
    ],
)
def test_memory_names_the_bad_argument(method, changes, named):
    """form:library "with a clear error that names the argument"."""
    from hindsight_memory.core.errors import InvalidArgumentError

    good = {
        "retain": {"bank_id": BANK, "conversation": talk("hello")},
        "recall": {"bank_id": BANK, "query": "Who?", "token_budget": 100},
        "reflect": {"bank_id": BANK, "query": "Who?"},
        "set_profile": {"bank_id": BANK, "profile": make_profile()},
        "get_profile": {"bank_id": BANK},
        "list_opinions": {"bank_id": BANK},
    }
    with make_memory(make_model()) as memory, pytest.raises(InvalidArgumentError, match=named):
        getattr(memory, method)(**(good[method] | changes))


@pytest.mark.parametrize("trait", ["skepticism", "literalism", "empathy"])
@pytest.mark.parametrize("value", [0, 6, 2.5, "3", None])
def test_traits_outside_1_to_5_are_rejected(trait, value):
    """form:library "wrong type, shape or range"."""
    from hindsight_memory.core.errors import InvalidArgumentError

    with pytest.raises(InvalidArgumentError, match=trait):
        make_profile(**{trait: value})


@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), float("inf"), "0.5", None])
def test_numbers_outside_0_to_1_are_rejected(value):
    """form:library "instead of failing deep inside or returning a wrong result"."""
    from hindsight_memory.cara.opinions import update_confidence
    from hindsight_memory.core.errors import InvalidArgumentError
    from hindsight_memory.prompting.schemas import Assessment

    with pytest.raises(InvalidArgumentError, match="bias_strength"):
        make_profile(bias_strength=value)
    with pytest.raises(InvalidArgumentError, match="confidence"):
        update_confidence(value, Assessment.REINFORCE, 0.15)
    with pytest.raises(InvalidArgumentError, match="step"):
        update_confidence(0.5, Assessment.REINFORCE, value)


@pytest.mark.parametrize(
    ("transcript", "mentioned_at", "named"),
    [(3, NOW, "transcript"), ("hello", datetime(2025, 3, 1), "mentioned_at"), ("hello", "today", "mentioned_at")],
)
def test_conversation_names_the_bad_field(transcript, mentioned_at, named):
    """form:library "Public functions reject arguments", whether when built or when retained."""
    from hindsight_memory.core.errors import InvalidArgumentError
    from hindsight_memory.tempr.extraction import Conversation

    with make_memory(make_model()) as memory, pytest.raises(InvalidArgumentError, match=named):
        memory.retain(BANK, Conversation(transcript=transcript, mentioned_at=mentioned_at, context="chat"))
