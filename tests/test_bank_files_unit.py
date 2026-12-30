"""Saving a bank to a file and loading it."""

from dataclasses import replace
from pathlib import Path

import pytest
import store_fixtures
from test_store_unit import PROFILE, filled, random_bank, same

from hindsight_memory.core.errors import BankNotFoundError, InvalidArgumentError
from hindsight_memory.core.records import Network
from hindsight_memory.store.bank_files import load_bank, save_bank
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.store.in_process import InProcessMemoryStore

pool = store_fixtures.pool
store = store_fixtures.store


@pytest.fixture
def saved(tmp_path: Path) -> Path:
    facts, entities, links = random_bank(0)
    facts[0] = replace(facts[0], network=Network.OPINION, confidence=0.35, context="줄\n바꿈", access_count=2)
    path = tmp_path / "bank"
    assert save_bank(filled(InProcessMemoryStore(), *facts, entities=entities, links=links), "b", path) == 40
    return path


def test_a_bank_survives_the_trip(saved: Path, store: MemoryStore) -> None:
    original = InProcessMemoryStore()
    load_bank(original, "b", saved)
    assert load_bank(store, "copy", saved) == 40
    before, after = original.list_page("b", "", 99), store.list_page("copy", "", 99)
    assert len(before) == 40
    assert all(map(same, before, after))
    ids = [fact.fact_id for fact in before]
    assert store.list_causal_links("copy", ids) == original.list_causal_links("b", ids) != []
    assert store.get_profile("copy") == PROFILE
    again = saved.with_name("again")
    save_bank(original, "b", again)
    assert again.read_bytes() == saved.read_bytes()


def test_a_file_with_an_opinion_without_a_confidence_is_still_read(saved: Path) -> None:
    text = saved.read_text()
    assert text.count('"confidence": 0.35') == 1
    saved.write_text(text.replace('"confidence": 0.35', '"confidence": null'))
    store = InProcessMemoryStore()
    load_bank(store, "b", saved)
    assert [each.confidence for each in store.list_page("b", "", 99) if each.network is Network.OPINION] == [0.5]


@pytest.mark.parametrize("keep", [0, 1, 20, -1])
def test_an_incomplete_file_is_refused(saved: Path, keep: int) -> None:
    lines = saved.read_text().splitlines(keepends=True)
    saved.write_text("".join(lines[:keep]))
    store = InProcessMemoryStore()
    with pytest.raises(InvalidArgumentError, match="complete bank file"):
        load_bank(store, "b", saved)
    with pytest.raises(BankNotFoundError):
        store.get_profile("b")


@pytest.mark.parametrize("text", ["not json", "[1]\n", '{"format": "other"}\n'])
def test_another_file_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "bank"
    path.write_text(text)
    with pytest.raises(InvalidArgumentError, match="complete bank file"):
        load_bank(InProcessMemoryStore(), "b", path)


def test_an_existing_bank_is_not_overwritten(saved: Path) -> None:
    store = filled(InProcessMemoryStore())
    with pytest.raises(InvalidArgumentError, match="bank_id must be new"):
        load_bank(store, "b", saved)


def test_a_failed_save_keeps_the_old_file(saved: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = saved.read_bytes()
    store = filled(InProcessMemoryStore())

    def fail(*_: object) -> None:
        raise RuntimeError("lost")

    monkeypatch.setattr(store, "copy_bank", fail)
    with pytest.raises(RuntimeError, match="lost"):
        save_bank(store, "b", saved)
    assert saved.read_bytes() == before
    assert [each.name for each in saved.parent.iterdir()] == ["bank"]
