"""What `Fidelity.OFFICIAL` changes: one test for each decision where the released code departs from the paper."""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest
import store_fixtures
from psycopg_pool import ConnectionPool
from test_evaluation_unit import question
from test_memory_unit import FORMED, observe
from test_memory_unit import extract as extract_alice
from test_retention_unit import answer, extract
from test_store_unit import NOW, about, entity, fact, filled

from hindsight_memory.core.config import Fidelity, Settings
from hindsight_memory.core.errors import InvalidArgumentError, StoreError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.core.records import DateRange, Embedding, EntityType, Fact, LinkKind, Network
from hindsight_memory.graph import entity_resolution
from hindsight_memory.graph.entity_resolution import KnownEntity, Mention
from hindsight_memory.official.cara.backgrounds import merge_background
from hindsight_memory.official.cara.opinions import OfficialOpinionKeeper, form_opinions
from hindsight_memory.official.cara.reflection import reflection_prompt
from hindsight_memory.official.graph import entity_links, link_multiplier, resolve_mention, temporal_weight
from hindsight_memory.official.judging import judge_answer
from hindsight_memory.official.memory import OfficialHindsightMemory
from hindsight_memory.official.prompting.prompts import (
    fact_extraction_prompt,
    observation_prompt,
    opinion_formation_prompt,
)
from hindsight_memory.official.prompting.schemas import OfficialRevision, Verdict
from hindsight_memory.official.ranking import (
    Candidate,
    blend_scores,
    rank_by_keywords,
    rank_by_similarity,
    temporal_score,
)
from hindsight_memory.official.stores import OfficialInProcessMemoryStore, OfficialPostgresMemoryStore
from hindsight_memory.official.tempr.retention import OfficialFactRecorder
from hindsight_memory.prompting.schemas import (
    FactExtractionResponse,
    FormedOpinion,
    ObservationExtractionResponse,
    OpinionExtractionResponse,
)
from hindsight_memory.ranking import channels
from hindsight_memory.store import in_process, postgres
from hindsight_memory.store.contract import MemoryStore, SearchScope
from hindsight_memory.tempr import retention
from hindsight_memory.tempr.extraction import Conversation, NarrativeFact
from hindsight_memory.tempr.observations import ObservationWriter
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

pool = store_fixtures.pool

OFFICIAL = Fidelity.OFFICIAL
SETTINGS = Settings(fidelity=OFFICIAL)
Script = dict[type, object]
SCRIPT: Script = {
    FactExtractionResponse: extract_alice,
    ObservationExtractionResponse: observe,
    OpinionExtractionResponse: FORMED,
}


@pytest.fixture(params=["in_process", "postgres"])
def store(request: pytest.FixtureRequest) -> MemoryStore:
    """Give every store in turn, with the official rules."""
    if request.param == "in_process":
        return OfficialInProcessMemoryStore()
    return OfficialPostgresMemoryStore(request.getfixturevalue("pool"))


@pytest.fixture
def memory(store: MemoryStore) -> Iterator[OfficialHindsightMemory]:
    """Open a memory with the official rules on the store."""
    tools = RecallTools(WordEmbedder(4), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: NOW)
    model = ScriptedLanguageModel("An answer.", SCRIPT)  # type: ignore[arg-type]
    with OfficialHindsightMemory(store, model, tools, SETTINGS) as opened:
        opened.set_profile("b", BankProfile("Marvin"))
        yield opened


def says(text: str, days: int = 0) -> Conversation:
    return Conversation(f"Alice said {text}.", NOW + timedelta(days=days))


def vector(*parts: float) -> Embedding:
    return np.array(parts, dtype=np.float32)


def test_official_reflect_stores_opinions_but_returns_none(memory: OfficialHindsightMemory) -> None:
    assert memory.reflect("b", "What about Alice?").new_opinions == ()
    assert [opinion.text for opinion in memory.list_opinions("b")] == ["I believe that i like Alice"]


def test_official_reflect_tells_when_it_lost_the_opinions(
    memory: OfficialHindsightMemory, store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert not memory.reflect("b", "What about Alice?").has_lost_opinions

    def fail(*_: object, **__: object) -> None:
        raise StoreError("the disk is full")

    monkeypatch.setattr(store, "add_facts", fail)
    reflection = memory.reflect("b", "What about Alice?")
    assert (reflection.answer, reflection.new_opinions, reflection.has_lost_opinions) == ("An answer.", (), True)


def test_official_reflect_leaves_observations_out(memory: OfficialHindsightMemory, store: MemoryStore) -> None:
    filled(store, replace(about("w", "a"), text="Alice sails"), entities=[entity("a", "Alice")])
    store.replace_observations("b", "a", [replace(about("o", "a", network=Network.OBSERVATION), text="Alice sails")])
    found = memory.reflect("b", "What about Alice?").facts
    assert [ranked.fact.fact_id for ranked in found] == ["w"]


def test_official_merges_a_background_only_when_asked_to(memory: OfficialHindsightMemory) -> None:
    with pytest.raises(InvalidArgumentError, match="extend_background"):
        memory.retain("b", says("hello"), background="You sail")
    memory.extend_background("b", "You sail")
    assert memory.get_profile("b").background == "An answer."


def test_official_observes_only_entities_with_five_facts(memory: OfficialHindsightMemory) -> None:
    for number in range(5):
        memory.retain("b", says("hello", days=2 * number))
        observed = [each for each in memory.store.list_page("b", "", 99) if each.network is Network.OBSERVATION]
        assert len(observed) == (number == 4)  # there at once, without waiting


def test_official_keeps_the_conversation_whatever_fails_in_a_summary(
    memory: OfficialHindsightMemory, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise RuntimeError("the embedding service is gone")

    monkeypatch.setattr(ObservationWriter, "_summarize", fail)
    for number in range(5):
        assert len(memory.retain("b", says("hello", days=2 * number)).facts) == 1
    assert [each.network for each in memory.store.list_page("b", "", 99)] == [Network.WORLD] * 5


def test_official_extraction_goes_piece_by_piece() -> None:
    _, model = extract(answer(), fidelity=OFFICIAL, transcript="Ann spoke. " * 700)
    assert len(model.prompts) == 3


def test_official_entities_have_no_type() -> None:
    named = answer(entities=[{"text": "Ann", "entity_type": "PERSON"}])
    for fidelity, expected in ((Fidelity.PAPER, EntityType.PERSON), (OFFICIAL, EntityType.OTHER)):
        (found,), _ = extract(named, fidelity=fidelity)
        assert [mention.entity_type for mention in found.mentions] == [expected]


def test_official_facts_are_ten_seconds_apart() -> None:
    event = answer(fact_kind="event", occurred_start="2024-05-01T00:00:00Z")
    facts, _ = extract(event, event, event, fidelity=OFFICIAL)
    first = facts[0]
    assert first.occurred is not None
    for number, each in enumerate(facts):
        offset = timedelta(seconds=10 * number)
        assert each.mentioned_at == first.mentioned_at + offset
        assert each.occurred == DateRange(first.occurred.start + offset, first.occurred.end + offset)


@pytest.mark.parametrize(("hours", "stored"), [(23, 0), (35, 0), (36, 1)])
def test_official_skips_a_copy_from_the_same_day(store: MemoryStore, hours: int, stored: int) -> None:
    store.save_profile("b", BankProfile("Marvin"))
    recorder = OfficialFactRecorder(store, WordEmbedder(4))
    first = NarrativeFact("Ann sails", Network.WORLD, NOW)
    assert len(recorder.record_facts("b", [first])) == 1
    assert len(recorder.record_facts("b", [replace(first, mentioned_at=NOW + timedelta(hours=hours))])) == stored


def test_official_goes_by_when_a_fact_began(store: MemoryStore) -> None:
    class SameVector(WordEmbedder):
        def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
            return [np.ones(4, np.float32) for _ in texts]

    store.save_profile("b", BankProfile("Marvin"))
    recorder = OfficialFactRecorder(store, SameVector(4))
    year_ago = NOW - timedelta(days=365)
    told_today = NarrativeFact("Ann sails", Network.WORLD, NOW, DateRange(year_ago, year_ago))
    assert len(recorder.record_facts("b", [told_today])) == 1
    assert len(recorder.record_facts("b", [replace(told_today, occurred=None)])) == 1
    assert recorder.record_facts("b", [told_today]) == []


def test_official_holds_an_opinion_from_a_conversation_as_certain(store: MemoryStore) -> None:
    store.save_profile("b", BankProfile("Marvin"))
    told = [NarrativeFact("Tea is best", Network.OPINION, NOW), NarrativeFact("Ann sails", Network.WORLD, NOW)]
    stored = OfficialFactRecorder(store, WordEmbedder(4)).record_facts("b", told)
    assert [fact.confidence for fact in stored] == [1.0, None]


def test_official_prompt_keeps_the_blank_lines() -> None:
    prompt = fact_extraction_prompt("x", NOW, "")
    assert prompt.user.startswith("Extract facts from the following text chunk.\n\n\nChunk: 1/1\n")
    assert "extracted separately.\n\n\n\n═" in prompt.system


def test_official_compares_names_with_difflib() -> None:
    # Levenshtein gives 7/12 here and difflib 14/19, so only one passes 0.6 together with a time score of 0.2.
    known = KnownEntity(entity("a", "Ann Lee-Park"))
    mention = Mention("Ann Lee", EntityType.PERSON, NOW)
    assert entity_resolution.resolve_mention(mention, [known]) is None
    assert resolve_mention(replace(mention, companions=frozenset({"x"})), [known]) is None
    near = KnownEntity(entity("a", "Ann Lee Pa"))
    assert entity_resolution.resolve_mention(mention, [near]) is None  # 0.5 * 7 / 10 + 0.2
    assert resolve_mention(mention, [near]) is near.entity  # 0.5 * 14 / 17 + 0.2


def test_official_links_to_fifty_facts_an_entity() -> None:
    others = [about(str(number), "a") for number in range(60)]
    assert len(entity_links(about("x", "a"), others)) == 50


@pytest.mark.parametrize(("hours", "weight"), [(0, 1.0), (12, 0.5), (23, 0.3)])
def test_official_weight_falls_in_a_straight_line(hours: int, weight: float) -> None:
    assert temporal_weight(timedelta(hours=hours), SETTINGS.graph) == pytest.approx(weight)


def test_official_causal_links_weigh_what_the_model_said(store: MemoryStore) -> None:
    causes = [{"target_fact_index": 1, "relation_type": "causes", "strength": 0.4}]
    narratives, _ = extract(answer(causal_relations=causes), answer(what="Bo left"), fidelity=OFFICIAL)
    for recorder, weight in ((OfficialFactRecorder, 0.4), (retention.FactRecorder, 1.0)):
        bank = recorder.__module__
        store.save_profile(bank, BankProfile("Marvin"))
        facts = recorder(store, WordEmbedder(4)).record_facts(bank, narratives)
        (link,) = store.list_causal_links(bank, [each.fact_id for each in facts])
        assert link.weight == pytest.approx(weight)


def test_official_does_not_favour_entity_links() -> None:
    (link,) = entity_links(about("x", "a"), [about("y", "a")])
    assert link.kind is LinkKind.ENTITY
    assert link_multiplier(link) == 1.0


def test_official_drops_facts_below_a_similarity(store: MemoryStore) -> None:
    facts = [
        replace(fact(name), embedding=vector(x, (1 - x * x) ** 0.5, 0, 0)) for name, x in (("a", 0.31), ("b", 0.29))
    ]
    query = vector(1, 0, 0, 0)
    assert [each.fact.fact_id for each in channels.rank_by_similarity(query, facts, 9)] == ["a", "b"]
    assert [each.fact.fact_id for each in rank_by_similarity(query, facts, 9)] == ["a"]
    found = filled(store, *facts).search_by_similarity(SearchScope("b", Network.WORLD), query, 9)
    assert [each.fact.fact_id for each in found] == ["a"]


def test_official_counts_words_like_ts_rank_cd(store: MemoryStore) -> None:
    texts = {"a": "sail sail and sail again on the long way home", "b": "the ship", "c": "the sail of the ship"}
    facts = [replace(fact(name), text=text) for name, text in texts.items()]
    expected = {"a": 0.3, "c": 0.2, "b": 0.1}
    for found in (
        rank_by_keywords("Ship, sail!", facts, 9),
        filled(store, *facts).search_by_keywords(SearchScope("b", Network.WORLD), "Ship, sail!", 9),
    ):
        assert [each.fact.fact_id for each in found] == list(expected)
        assert [each.score for each in found] == pytest.approx(list(expected.values()))


def test_official_scores_never_go_below_zero() -> None:
    asked, outside = (
        DateRange(NOW, NOW + timedelta(days=1)),
        DateRange(NOW - timedelta(days=9), NOW + timedelta(hours=1)),
    )
    assert channels.temporal_score(outside, asked) < 0
    assert temporal_score(outside, asked) == 0.0


def test_official_mixes_the_channels_into_the_last_order() -> None:
    old = replace(fact("old"), occurred=DateRange(NOW - timedelta(days=730), NOW))
    new = replace(fact("new"), occurred=DateRange(NOW, NOW))
    candidates = [Candidate(old, 0.03, 0.9), Candidate(new, 0.01), Candidate(fact("none"), 0.02)]
    assert blend_scores(candidates, [0.0, 0.0, 800.0], NOW) == pytest.approx(
        [0.3 + 0.2 + 0.09 + 0.01, 0.3 + 0.0 + 0.05 + 0.1, 0.6 + 0.1 + 0.05 + 0.05]
    )
    assert blend_scores([Candidate(new, 0.01)], [-800.0], NOW) == pytest.approx([0.1 + 0.05 + 0.1])


def test_official_profile_has_no_bias_strength() -> None:
    profiles = [BankProfile("Ann", Disposition(bias_strength=beta)) for beta in (0.0, 0.5, 1.0)]
    texts = {reflection_prompt(profile, "Why?", []).user for profile in profiles}
    assert len(texts) == 1
    assert "Influence" not in texts.pop()


def test_official_system_message_has_only_the_traits() -> None:
    profile = BankProfile("Marvin", background="I sail.")
    prompt = reflection_prompt(profile, "Who?", [])
    for part in ("Marvin", "I sail."):
        assert part not in prompt.system
        assert part in prompt.user


def revising(store: MemoryStore, **revision: object) -> Callable[[Sequence[Fact]], list[Fact]]:
    answered = OfficialRevision.model_validate({"reasoning": "because"} | revision)
    model = ScriptedLanguageModel(structured_answers={OfficialRevision: answered})
    keeper = OfficialOpinionKeeper(store, model, WordEmbedder(4), SETTINGS)
    return lambda facts: keeper.reinforce("b", facts)


def test_official_looks_for_opinions_by_entity_only(store: MemoryStore) -> None:
    news = about("n", "a")
    related, similar = about("o", "a", network=Network.OPINION), about("s", network=Network.OPINION)
    filled(store, news, related, similar, entities=[entity("a")])
    revised = revising(store, action="keep", new_confidence=0.9)([news])
    assert [opinion.fact_id for opinion in revised] == ["o"]


@pytest.mark.parametrize(
    ("revision", "expected"),
    [
        ({"action": "keep", "new_confidence": 0.505}, None),
        ({"action": "keep", "new_confidence": 0.62}, (None, 0.62)),
        ({"action": "update", "new_confidence": 0.1}, (None, 0.1)),
        ({"action": "update", "new_confidence": 0.1, "new_opinion_text": "I doubt it"}, ("I doubt it", 0.1)),
    ],
)
def test_official_model_writes_the_confidence_itself(
    store: MemoryStore, revision: dict[str, object], expected: tuple[str | None, float] | None
) -> None:
    opinion, news = about("o", "a", network=Network.OPINION), about("n", "a")
    filled(store, opinion, news, entities=[entity("a")])
    revised = revising(store, **revision)([news])
    changes = [(each.text, each.confidence) for each in revised]
    assert changes == ([] if expected is None else [(expected[0] or opinion.text, expected[1])])


def test_official_merges_in_one_request() -> None:
    model = ScriptedLanguageModel("I bake and sail.")
    merge_background(model, "I bake.", "You sail")
    assert len(model.prompts) == 1


def test_official_opinion_prompt_is_the_longer_one() -> None:
    assert "THIRD-PERSON - DO NOT USE" in opinion_formation_prompt("Q", "A").user


def test_official_observation_prompt_mentions_personality() -> None:
    assert "personality influence" in observation_prompt("Kim", []).system


def test_official_judge_answers_with_a_schema() -> None:
    judge = ScriptedLanguageModel(structured_answers={Verdict: Verdict(is_correct=True, explanation="")})
    assert judge_answer(judge, question(), "Ann")
    assert set(Verdict.model_json_schema()["properties"]) == {"correct", "reasoning"}


def test_official_compares_when_facts_began(store: MemoryStore) -> None:
    month = DateRange(NOW, NOW + timedelta(days=30))
    long, near = replace(about("long", "a"), occurred=month, entity_ids=()), replace(about("near", "a"), entity_ids=())
    store.save_profile("b", BankProfile("Marvin"))
    store.add_facts("b", [long, replace(near, mentioned_at=NOW + timedelta(hours=12))], [], [])
    links = store.list_links(SearchScope("b", Network.WORLD), ["long"], 9)
    weights = {link.target_id: link.weight for link in links if link.kind is LinkKind.TEMPORAL}
    assert weights == {"near": pytest.approx(0.5)}


def test_official_entity_links_go_both_ways(pool: ConnectionPool) -> None:
    facts = [replace(about(f"{number:02}", "a"), mentioned_at=NOW + timedelta(hours=number)) for number in range(60)]
    wanted = {(link.source_id, link.target_id) for each in facts for link in entity_links(each, facts)}
    assert all((target, source) in wanted for source, target in wanted)
    assert ("55", "05") in wanted
    assert ("55", "04") not in wanted


def test_official_links_are_the_same_in_both_stores(pool: ConnectionPool) -> None:
    stores = (OfficialInProcessMemoryStore(), OfficialPostgresMemoryStore(pool))
    facts = [
        replace(about(f"{number:02}", "a"), mentioned_at=NOW + timedelta(days=number), batch_id=str(number // 8))
        for number in range(120)
    ]
    found = []
    for each in stores:
        filled(each, *facts, entities=[entity("a")])
        links = each.list_links(SearchScope("b", Network.WORLD), ["00", "60", "99"], 200)
        found.append({(link.source_id, link.target_id, link.kind) for link in links})
    assert found[0] == found[1]
    of_sixty = [kind for source, _, kind in found[0] if source == "60"]
    assert (of_sixty.count(LinkKind.ENTITY), of_sixty.count(LinkKind.SEMANTIC)) == (100, 10)


def test_official_keywords_also_search_the_context(pool: ConnectionPool) -> None:
    released: list[MemoryStore] = [OfficialInProcessMemoryStore(), OfficialPostgresMemoryStore(pool)]
    paper: list[MemoryStore] = [in_process.InProcessMemoryStore(), postgres.PostgresMemoryStore(pool)]
    for stores, expected in ((released, ["1"]), (paper, [])):
        for each in stores:
            each.delete_bank("b")
            filled(each, replace(about("1"), context="regatta"))
            found = each.search_by_keywords(SearchScope("b", Network.WORLD), "regatta", 9)
            assert [ranked.fact.fact_id for ranked in found] == expected


def test_official_links_facts_of_one_conversation_apart_from_older_ones(store: MemoryStore) -> None:
    recorder = OfficialFactRecorder(store, WordEmbedder(4))
    filled(store)

    def remember(days: int, letters: str) -> list[Fact]:
        answers = [answer(what=f"Alice said hello {letter}") for letter in letters]
        facts, _ = extract(*answers, fidelity=OFFICIAL)
        return recorder.record_facts(
            "b", [replace(each, mentioned_at=each.mentioned_at + timedelta(days=days)) for each in facts]
        )

    older, together = remember(0, "abcdefg"), remember(9, "hijklmn")
    links = store.list_links(SearchScope("b", Network.WORLD), [together[0].fact_id], 100)
    similar = {link.target_id for link in links if link.kind is LinkKind.SEMANTIC}
    assert len(similar & {fact.fact_id for fact in older}) == 5
    assert len(similar & {fact.fact_id for fact in together}) == 5


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        ("I think tea is better", "I think tea is better"),
        ("In my view tea is better", "In my view tea is better"),
        ("The speaker believes that tea is better", "I believe that tea is better"),
        ("they thinks tea is better", "I think tea is better"),
        ("The user considers tea better", "I believe that i consider tea better"),
        ("Tea is better", "I believe that tea is better"),
    ],
)
def test_official_opinions_are_put_into_the_first_person(said: str, kept: str) -> None:
    formed = FormedOpinion(opinion=said, confidence=0.8, reasoning="taste")
    model = ScriptedLanguageModel(
        structured_answers={OpinionExtractionResponse: OpinionExtractionResponse(opinions=[formed])}
    )
    (opinion,) = form_opinions(model, "Tea or coffee?", "Tea.")
    assert (opinion.opinion, opinion.confidence) == (kept, 0.8)
