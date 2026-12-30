"""What an answer reads besides the recalled facts, and what a bank keeps for it."""

from dataclasses import replace
from pathlib import Path

import pytest
import store_fixtures
import test_memory_unit
from test_memory_unit import Open as OpenMemory
from test_memory_unit import say
from test_store_unit import fact, filled

from hindsight_memory import AUTHORS_SCORING_CONTEXT, ExtraContext, Fidelity, Settings
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import Network
from hindsight_memory.engine.memory import HindsightMemory
from hindsight_memory.ranking.fusion import cut_to_tokens
from hindsight_memory.store.bank_files import load_bank, save_bank
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordCounter

pool = store_fixtures.pool
store = store_fixtures.store
open_memory = test_memory_unit.open_memory

TITLE = "WORD FOR WORD"
SPOKEN = "Bob waved. Alice said hello."


def remember(open_memory: OpenMemory, context: ExtraContext) -> HindsightMemory:
    memory = open_memory(Settings(extra_context=context))
    memory.retain("b", replace(say("hello"), transcript=SPOKEN))
    assert memory.wait_for_observations(30)
    return memory


def last_answer_prompt(memory: HindsightMemory) -> str:
    model = memory._model
    assert isinstance(model, ScriptedLanguageModel)
    return next(prompt.user for prompt in reversed(model.prompts) if prompt.user.startswith("Here's what I know"))


def test_by_default_nothing_is_added_or_kept(open_memory: OpenMemory) -> None:
    memory = remember(open_memory, ExtraContext())
    reflection = memory.reflect("b", "What did Alice say?")
    assert reflection.transcripts == ()
    assert TITLE not in last_answer_prompt(memory)
    assert memory.store.copy_bank("b").transcripts == {}
    assert Settings() == Settings(extra_context=ExtraContext(0, 0))


def test_a_transcript_is_read_with_its_date_beside_the_facts(open_memory: OpenMemory) -> None:
    memory = remember(open_memory, ExtraContext(transcript_tokens=100))
    reflection = memory.reflect("b", "What did Alice say?")
    assert reflection.transcripts == (f"Conversation of Wednesday, May 01, 2024:\n{SPOKEN}",)
    asked = last_answer_prompt(memory)
    assert TITLE in asked
    assert "Bob waved." in asked
    assert "Alice talks" in asked  # summaries still compete with the facts, as they do by default


def test_conversations_share_one_limit_and_the_better_fact_goes_first(open_memory: OpenMemory) -> None:
    memory = open_memory(Settings(extra_context=ExtraContext(transcript_tokens=12)))
    for word in ("tea", "rain"):
        memory.retain("b", say(word))
    transcripts = memory.recollect("b", "rain", 100).transcripts
    assert "rain" in transcripts[0]
    assert sum(WordCounter().count_tokens(text) for text in transcripts) <= 12
    assert len(transcripts) == 2
    assert "tea" not in transcripts[1]  # cut off


def test_summaries_get_their_own_limit(open_memory: OpenMemory) -> None:
    memory = remember(open_memory, ExtraContext(summary_tokens=2))
    # Three tokens hold the fact alone. Its summary has two more of its own.
    found = memory.recollect("b", "What did Alice say?", 3)
    assert [ranked.fact.network for ranked in found.facts] == [Network.WORLD, Network.OBSERVATION]
    assert found.transcripts == ()
    memory.reflect("b", "What did Alice say?")
    assert last_answer_prompt(memory).count("Alice talks") == 1


def test_a_summary_that_does_not_fit_is_left_out(open_memory: OpenMemory) -> None:
    memory = remember(open_memory, ExtraContext(summary_tokens=1))
    assert [ranked.fact.network for ranked in memory.recollect("b", "Alice", 100).facts] == [Network.WORLD]


def test_both_can_be_on(open_memory: OpenMemory) -> None:
    found = remember(open_memory, AUTHORS_SCORING_CONTEXT).recollect("b", "Alice", 100)
    assert len(found.facts) == 2
    assert len(found.transcripts) == 1


def test_forgetting_a_fact_forgets_its_conversation(open_memory: OpenMemory) -> None:
    memory = remember(open_memory, ExtraContext(transcript_tokens=100))
    (kept,) = [each for each in memory.store.list_page("b", "", 9) if each.network is Network.WORLD]
    assert memory.store.list_transcripts("b", [kept.batch_id, "other"]) == {kept.batch_id: SPOKEN}
    memory.delete_facts("b", [kept.fact_id])
    assert memory.store.list_transcripts("b", [kept.batch_id]) == {}


def test_transcripts_move_with_their_bank(store: MemoryStore, tmp_path: Path) -> None:
    filled(store)
    store.add_facts("b", [replace(fact("1"), batch_id="day")], [], [], transcript="안녕\nhi")
    save_bank(store, "b", tmp_path / "bank")
    load_bank(store, "again", tmp_path / "bank")
    loaded = InProcessMemoryStore()
    load_bank(loaded, "b", tmp_path / "bank")
    assert store.list_transcripts("again", ["day"]) == loaded.list_transcripts("b", ["day"]) == {"day": "안녕\nhi"}


def test_a_text_is_cut_only_when_it_is_too_long() -> None:
    counter = WordCounter()
    assert cut_to_tokens("one two three", 3, counter) == "one two three"
    assert counter.count_tokens(cut_to_tokens("one two three", 2, counter)) == 2
    assert cut_to_tokens("one two three", 0, counter).strip() == ""


def test_wrong_limits_are_refused() -> None:
    with pytest.raises(InvalidArgumentError, match="must not be negative"):
        ExtraContext(transcript_tokens=-1)
    with pytest.raises(InvalidArgumentError, match="reads only facts"):
        Settings(fidelity=Fidelity.OFFICIAL, extra_context=AUTHORS_SCORING_CONTEXT)
