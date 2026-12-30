"""From a conversation to stored facts."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
import store_fixtures

from hindsight_memory.core.config import Fidelity
from hindsight_memory.core.errors import BankNotFoundError, InvalidArgumentError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import CausalRelation, DateRange, EntityType, Network
from hindsight_memory.graph.entity_resolution import Mention
from hindsight_memory.official.config import CHUNK_CHARS
from hindsight_memory.official.tempr import extraction as official
from hindsight_memory.prompting.schemas import ExtractedFact, FactExtractionResponse
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.tempr.extraction import Conversation, FactExtractor, NarrativeFact, embedding_text
from hindsight_memory.tempr.retention import FactRecorder
from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

pool = store_fixtures.pool
store = store_fixtures.store

NOW = datetime(2024, 5, 1, 9, tzinfo=timezone(timedelta(hours=9)))


def answer(**changes: object) -> dict[str, object]:
    blank = {"what": "Ann moved", "when": "N/A", "where": " ", "who": "n/a", "why": "N/A", "fact_type": "world"}
    return blank | changes


def extract(
    *answers: dict[str, object], fidelity: Fidelity = Fidelity.PAPER, transcript: str = "text"
) -> tuple[list[NarrativeFact], ScriptedLanguageModel]:
    facts = [ExtractedFact.model_validate(each) for each in answers]
    model = ScriptedLanguageModel(structured_answers={FactExtractionResponse: FactExtractionResponse(facts=facts)})
    extractor = FactExtractor(model) if fidelity is Fidelity.PAPER else official.OfficialFactExtractor(model)
    return extractor.extract_facts(Conversation(transcript, NOW)), model


def test_only_filled_dimensions_reach_the_text() -> None:
    full = answer(when="Monday", where="Oslo", who="Ann", why="for work")
    (short, long), _ = extract(answer(), full)
    assert short.text == "Ann moved"
    assert long.text == "Ann moved | When: Monday | Where: Oslo | Involving: Ann | for work"


@pytest.mark.parametrize(
    ("start", "end", "hours"),
    [
        ("2024-05-01T09:00:00", "2024-05-01T11:00:00", (0, 2)),
        ("2024-05-01T00:00:00Z", None, (0, 0)),
        (None, "2024-05-01T00:00:00Z", (0, 0)),
        ("2024-05-01T02:00:00Z", "2024-05-01T00:00:00Z", (2, 2)),
        ("last week", "", None),
    ],
)
def test_partial_times_still_make_a_range(start: str | None, end: str | None, hours: tuple[int, int] | None) -> None:
    (fact,), _ = extract(answer(occurred_start=start, occurred_end=end))
    assert fact.occurred == (hours and DateRange(*(NOW + timedelta(hours=each) for each in hours)))


@pytest.mark.parametrize(
    ("start", "end", "days"),
    [
        ("2024-02", "2024-02", "2024-02-01 2024-02-29"),
        ("2024-02", None, "2024-02-01 2024-02-29"),
        (None, "2023", "2023-01-01 2023-12-31"),
        ("2023-11", "2024", "2023-11-01 2024-12-31"),
        ("2024-02", "soon", "2024-02-01 2024-02-29"),
        ("2024-13", None, None),
    ],
)
def test_a_month_or_year_is_the_whole_period(start: str | None, end: str | None, days: str | None) -> None:
    (fact,), _ = extract(answer(occurred_start=start, occurred_end=end))
    assert (fact.occurred and f"{fact.occurred.start:%F} {fact.occurred.end:%F}") == days


def test_causes_that_point_nowhere_are_dropped() -> None:
    causes = [{"target_fact_index": index, "relation_type": "causes", "strength": 0.5} for index in (-1, 0, 1, 2)]
    (fact, _), _ = extract(answer(causal_relations=causes), answer())
    assert fact.causes == ((1, CausalRelation.CAUSES),)


def test_a_name_is_mentioned_once() -> None:
    (fact,), _ = extract(answer(entities=[{"text": "Ann"}, {"text": "ANN "}, {"text": " "}, {"text": "Bo"}]))
    assert [(each.name, set(each.companions)) for each in fact.mentions] == [("ANN", {"Bo"}), ("Bo", {"ANN"})]


def test_the_official_code_reads_piece_by_piece() -> None:
    transcript = "Ann spoke. " * 700
    cause = {"target_fact_index": 1, "relation_type": "enables", "strength": 0.5}
    facts, model = extract(
        answer(causal_relations=[cause], occurred_start="2024-05-01"),
        answer(),
        fidelity=Fidelity.OFFICIAL,
        transcript=transcript,
    )
    pieces = [prompt.user.split("Text:\n")[1] for prompt in model.prompts]
    assert len(pieces) == 3
    assert max(map(len, pieces)) <= CHUNK_CHARS
    assert "".join(pieces).replace(" ", "").replace(".", "") == transcript.replace(" ", "").replace(".", "")
    assert [fact.causes for fact in facts[::2]] == [((index, CausalRelation.ENABLES),) for index in (1, 3, 5)]
    assert facts[0].occurred is None


def test_text_without_breaks_is_cut_too() -> None:
    _, model = extract(fidelity=Fidelity.OFFICIAL, transcript="x" * (CHUNK_CHARS + 1))
    assert len(model.prompts) == 2


def narrative(text: str, *names: str, hours: float = 0) -> NarrativeFact:
    moment = NOW + timedelta(hours=hours)
    mentions = tuple(Mention(name, EntityType.PERSON, moment, frozenset(names) - {name}) for name in names)
    return NarrativeFact(text, Network.WORLD, moment, mentions=mentions)


@pytest.fixture
def recorder(store: MemoryStore) -> FactRecorder:
    store.save_profile("b", BankProfile("Ann"))
    return FactRecorder(store, WordEmbedder(4))


def test_the_embedded_text_has_a_date() -> None:
    happened = DateRange(datetime(2023, 3, 2, tzinfo=UTC), datetime(2023, 4, 2, tzinfo=UTC))
    assert embedding_text(narrative("Ann moved")) == "Ann moved (happened in May 2024)"
    assert embedding_text(NarrativeFact("x", Network.WORLD, NOW, happened)) == "x (happened in March 2023)"


def test_mentions_of_one_write_share_an_entity(recorder: FactRecorder, store: MemoryStore) -> None:
    first, second = recorder.record_facts("b", [narrative("one", "Ann"), narrative("two", "ann", "Bo", hours=2)])
    assert first.entity_ids == second.entity_ids[:1]
    (later,) = recorder.record_facts("b", [narrative("three", "BO")])
    assert later.entity_ids == second.entity_ids[1:]
    names = {known.entity.name: known.entity.last_seen for known in store.list_entities("b")}
    assert names == {"Ann": NOW + timedelta(hours=2), "Bo": NOW + timedelta(hours=2)}


def test_an_opinion_is_about_the_known_entities_it_names(recorder: FactRecorder) -> None:
    (fact,) = recorder.record_facts("b", [narrative("one", "Ann", "Bo")])
    opinion = NarrativeFact("I think ann beats Bob", Network.WORLD, NOW)
    stored = recorder.record_opinion("b", opinion, 0.4, "a question")
    assert stored.entity_ids == fact.entity_ids[:1]
    assert (stored.network, stored.confidence, stored.context) == (Network.OPINION, 0.4, "a question")


def test_nothing_is_stored_for_bad_input(recorder: FactRecorder, store: MemoryStore) -> None:
    assert recorder.record_facts("b", []) == []
    with pytest.raises(BankNotFoundError):
        recorder.record_facts("none", [])
    with pytest.raises(InvalidArgumentError, match="confidence"):
        recorder.record_opinion("b", narrative("x"), 1.5)
    assert store.list_page("b", "", 9) == []
