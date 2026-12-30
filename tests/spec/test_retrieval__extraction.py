"""From a conversation to narrative facts, and the prompts of the appendix."""

import pytest
from helpers_retrieval import (
    BANK,
    NOW,
    FixedEmbedder,
    StoreProbe,
    assert_verbatim,
    axis,
    day,
    extracted,
    extraction_model,
    fill_store,
    make_entity,
    make_fact,
    make_memory,
    make_profile,
    plain,
    prompt_text,
    talk,
)

EXTRACTION = """
Extract facts from text into structured format with FOUR required dimensions - BE EXTREMELY
DETAILED.
FACT FORMAT - ALL FIVE DIMENSIONS REQUIRED - MAXIMUM VERBOSITY
For EACH fact, CAPTURE ALL DETAILS - NEVER SUMMARIZE OR OMIT:
1) what: WHAT happened - COMPLETE description with ALL specifics (objects, actions, quantities,
details)
2) when: WHEN it happened - ALWAYS include temporal info with DAY OF WEEK
• Always include the day name: Monday, Tuesday, Wednesday, Thursday, Friday, Saturday,
Sunday
• Format: “day_name, month day, year” (e.g., “Saturday, June 9, 2024”)
• 3) where: WHERE it happened or is about - SPECIFIC locations, places, areas, regions (if applicable)
4) who: WHO is involved - ALL people/entities with FULL relationships and background
5) why: WHY it matters - ALL emotions, preferences, motivations, significance, nuance
• For assistant facts: MUST include what the user asked/requested that triggered this!
• Plus: fact_type, fact_kind, entities, occurred_start/end (for structured dates), where (structured
location)
VERBOSITY REQUIREMENT: Include EVERY detail mentioned. More detail is ALWAYS better
than less.
COREFERENCE RESOLUTION (CRITICAL)
When text uses BOTH a generic relation AND a name for the same person, LINK THEM!
Example:
• Input: “My roommate Emily got married. She works at Google.”
• Correct: “Emily (the user’s roommate) got married. She works at Google.”
• Wrong: Treating “my roommate” and “Emily” as separate entities
"""

OPINION = """
Extract any NEW opinions or perspectives from the answer below and rewrite them in FIRST-PERSON
as if YOU are stating the opinion directly.
ORIGINAL QUESTION:
{query}
ANSWER PROVIDED:
{text}
Your task: Find opinions in the answer and rewrite them AS IF YOU ARE THE ONE SAYING THEM.
An opinion is a judgment, viewpoint, or conclusion that goes beyond just stating facts.
IMPORTANT: Do NOT extract statements like:
• “I don’t have enough information”
• “The facts don’t contain information about X”
• “I cannot answer because...”
• ONLY extract actual opinions about substantive topics.
CRITICAL FORMAT REQUIREMENTS:
1) ALWAYS start with first-person phrases: “I think...”, “I believe...”, “In my view...”, “I’ve come to
believe...”, “Previously I thought... but now...”
2) NEVER use third-person: Do NOT say “The speaker thinks...” or “They believe...” - always use “I”
3) Include the reasoning naturally within the statement
4) Provide a confidence score (0.0 to 1.0)
CORRECT Examples (First-Person):
• “I think Alice is more reliable because she consistently delivers on time and writes clean code”
• “Previously I thought all engineers were equal, but now I feel that experience and track record
really matter”
• “I believe reliability is best measured by consistent output over time”
• “I’ve come to believe that track records are more important than potential”
"""

OBSERVATION_SYSTEM = """
You are an objective observer synthesizing facts about an entity. Generate clear, factual observations
without opinions or behavioral profile influence. Be concise and accurate.
"""

OBSERVATION_START = "Based on the following facts about “Alice”, generate a list of key observations."

OBSERVATION_TASK = """
Your task: Synthesize the facts into clear, objective observations about Alice.
GUIDELINES:
1. Each observation should be a factual statement about Alice
2. Combine related facts into single observations where appropriate
3. Be objective - do not add opinions, judgments, or interpretations
4. Focus on what we KNOW about Alice, not what we assume
5. Include observations about: identity, characteristics, roles, relationships, activities
6. Write in third person (e.g., “John is...” not “I think John is...”)
7. If there are conflicting facts, note the most recent or most supported one
EXAMPLES of good observations:
• “John works at Google as a software engineer”
• “John is detail-oriented and methodical in his approach”
• “John collaborates frequently with Sarah on the AI project”
• “John joined the company in 2023”
• EXAMPLES of bad observations (avoid these):
• “John seems like a good person” (opinion/judgment)
• “John probably likes his job” (assumption)
• “I believe John is reliable” (first-person opinion)
• Generate 3-7 observations based on the available facts. If there are very few facts, generate fewer
observations.
"""

PLAYLIST = (
    "Alice and Bob discussed naming their summer party playlist. Bob suggested Summer Vibes because it is catchy "
    "and seasonal, but Alice wanted something more unique. They ultimately decided on Beach Beats as the final name."
)


def extract(*facts, conversation=None):
    """Extract scripted facts and return them with the model."""
    from hindsight_memory.tempr.extraction import FactExtractor

    model = extraction_model(*facts)
    return FactExtractor(model).extract_facts(conversation or talk()), model


# --- extraction ---


def test_one_call_gives_facts_metadata_and_entities():
    """Recall "into narrative facts and associated metadata"; Recognition and Disambiguation "identifies entity mentions during"."""
    from hindsight_memory.core.records import EntityType, Network

    named = [{"text": "Alice", "entity_type": EntityType.PERSON}, {"text": "Oslo", "entity_type": EntityType.LOCATION}]

    (fact,), model = extract(extracted(entities=named))

    assert len(model.prompts) == 1
    assert "Alice moved to Oslo" in fact.text
    assert fact.network is Network.WORLD
    assert fact.mentioned_at == NOW
    assert fact.occurred is None
    assert fact.causes == ()
    assert [(mention.name, mention.entity_type) for mention in fact.mentions] == [
        ("Alice", EntityType.PERSON),
        ("Oslo", EntityType.LOCATION),
    ]
    assert [{name.casefold() for name in mention.companions} for mention in fact.mentions] == [{"oslo"}, {"alice"}]


@pytest.mark.parametrize("count", [0, 1, 2, 5, 7])
def test_a_conversation_is_extracted_whole_and_no_fact_is_dropped(count):
    """Two to five is what the model is asked for. More are kept.

    Chunking Strategy our decision, our decision
    """
    transcript = "START " + "Alice: we sailed on. " * 1000 + "END"
    facts = [extracted(f"trip{index}x happened") for index in range(count)]

    found, model = extract(*facts, conversation=talk(transcript))

    assert len(model.prompts) == 1
    assert plain(transcript) in plain(prompt_text(model.prompts[0]))
    assert "2-5" in prompt_text(model.prompts[0]).replace("–", "-")
    assert len(found) == count
    assert all(f"trip{index}x happened" in fact.text for index, fact in enumerate(found))


def test_fact_text_keeps_what_who_and_why():
    """Recall "preserve context and reasoning across"
    Chunking Strategy "include all relevant participants"
    Extraction Pipeline "who did or said what in the conversation"
    Extraction Pipeline "preservation of explicit reasoning or justifications"
    """
    answer = extracted(PLAYLIST, who="Alice (host), Bob (her brother)", why="Beach Beats sounded playful")

    (fact,), _ = extract(answer)

    assert PLAYLIST in fact.text
    assert "Alice (host), Bob (her brother)" in fact.text
    assert "Beach Beats sounded playful" in fact.text


def test_an_exchange_is_stored_as_one_fact():
    """Chunking Strategy "we store a single narrative fact"."""
    lines = "Bob: Summer Vibes?\nAlice: Something unique.\nBob: Beach Beats?\nAlice: I like it.\nBob: Done."
    with make_memory(extraction_model(extracted(PLAYLIST))) as memory:
        memory.set_profile(BANK, make_profile())
        outcome = memory.retain(BANK, talk(lines))
        stored = memory.store.list_page(BANK, "", 10)

    assert len(outcome.facts) == 1
    assert PLAYLIST in outcome.facts[0].text
    assert [fact.fact_id for fact in stored] == [outcome.facts[0].fact_id]


def test_a_relation_and_a_name_become_one_mention():
    """Extraction Pipeline "to identify entity mentions and their referents"."""
    from hindsight_memory.core.records import EntityType

    emily = extracted(
        "Emily (the user's roommate) got married", entities=[{"text": "Emily", "entity_type": EntityType.PERSON}]
    )

    (fact,), model = extract(emily, conversation=talk("My roommate Emily got married. She works at Google."))

    assert "COREFERENCE RESOLUTION (CRITICAL)" in model.prompts[0].user
    assert [mention.name for mention in fact.mentions] == ["Emily"]
    assert "Emily (the user's roommate)" in fact.text


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ("2024-06-03T00:00:00+00:00", "2024-06-09T23:00:00+00:00", (day(2024, 6, 3, 0), day(2024, 6, 9, 23))),
        ("2024-06-03T02:00:00+02:00", "2024-06-03T02:00:00+02:00", (day(2024, 6, 3, 0), day(2024, 6, 3, 0))),
        ("2024-03-01T00:00:00Z", "2024-03-31T23:00:00Z", (day(2024, 3, 1, 0), day(2024, 3, 31, 23))),
        (None, None, None),
    ],
)
def test_times_become_an_absolute_range(start, end, expected):
    """Extraction Pipeline "convert relative time references"; §6.1 "LLM-powered fact extraction with temporal ranges"."""
    with make_memory(extraction_model(extracted(occurred_start=start, occurred_end=end))) as memory:
        memory.set_profile(BANK, make_profile())
        (fact,) = memory.retain(BANK, talk("Alice: I moved last week.")).facts

    assert (fact.occurred and (fact.occurred.start, fact.occurred.end)) == expected
    assert fact.mentioned_at == NOW


def test_the_model_is_told_when_the_conversation_was_held():
    """Extraction Pipeline "convert relative time references" needs the moment they are relative to."""
    _, model = extract(extracted())
    prompt = prompt_text(model.prompts[0])

    assert "2024-06-12" in prompt or "June 12, 2024" in prompt


@pytest.mark.parametrize(
    ("fact_type", "network"),
    [("world", "WORLD"), ("experience", "EXPERIENCE"), ("opinion", "OPINION"), ("assistant", "EXPERIENCE")],
)
def test_fact_type_selects_the_network(fact_type, network):
    """What the assistant did is its own experience.

    Extraction Pipeline "fact type classification to assign"
    """
    from hindsight_memory.core.records import Network

    (fact,), _ = extract(extracted(fact_type=fact_type))

    assert fact.network is Network[network]


@pytest.mark.parametrize("name", ["PERSON", "ORGANIZATION", "LOCATION", "PRODUCT", "CONCEPT", "OTHER"])
def test_each_entity_carries_its_type(name):
    """Extraction Pipeline our decision"""
    from hindsight_memory.core.records import EntityType

    (fact,), _ = extract(extracted(entities=[{"text": "Beacon", "entity_type": EntityType[name]}]))

    assert [(mention.name, mention.entity_type) for mention in fact.mentions] == [("Beacon", EntityType[name])]
    assert len(EntityType) == 6


def test_an_unknown_entity_type_is_refused():
    """Extraction Pipeline our decision"""
    from pydantic import ValidationError

    from hindsight_memory.prompting.schemas import ExtractedEntity

    with pytest.raises(ValidationError, match="entity_type"):
        ExtractedEntity.model_validate({"text": "Beacon", "entity_type": "ANIMAL"})


def test_the_embedded_text_names_the_time():
    """Extraction Pipeline "human-readable time reference derived from the normalized timestamps"."""
    from hindsight_memory.tempr.extraction import embedding_text
    from hindsight_memory.tempr.retention import FactRecorder

    dated = extracted(occurred_start="2022-03-05T00:00:00+00:00", occurred_end="2022-03-05T00:00:00+00:00")
    (fact,), _ = extract(dated)
    embedder = FixedEmbedder()

    FactRecorder(fill_store([]), embedder).record_facts(BANK, [fact])

    text = embedding_text(fact)
    assert fact.text in text
    added = text.replace(fact.text, "")
    assert "March" in added
    assert "2022" in added
    assert text in embedder.texts


@pytest.mark.parametrize("relation", ["CAUSES", "CAUSED_BY", "ENABLES", "PREVENTS"])
def test_causes_named_by_the_model_become_causal_links(relation):
    """Entity Link Structure "extracted by the LLM and represent cause-effect relationships"."""
    from hindsight_memory.core.records import CausalRelation, LinkKind, Network
    from hindsight_memory.store.contract import SearchScope
    from hindsight_memory.tempr.retention import FactRecorder

    cause = {"target_fact_index": 1, "relation_type": CausalRelation[relation], "strength": 1.0}
    found, _ = extract(extracted("Rain fell", causal_relations=[cause]), extracted("The match was cancelled"))
    store = fill_store([])

    first, second = FactRecorder(store, FixedEmbedder()).record_facts(BANK, found)

    assert [fact.causes for fact in found] == [((1, CausalRelation[relation]),), ()]
    scope = SearchScope(bank_id=BANK, network=Network.WORLD, period=None)
    causal = [link for link in store.list_links(scope, [first.fact_id], 100) if link.kind is LinkKind.CAUSAL]
    assert {(link.source_id, link.target_id, link.relation) for link in causal} == {
        (first.fact_id, second.fact_id, CausalRelation[relation])
    }


# --- prompts ---


def test_extraction_prompt_is_the_appendix_text():
    """Appendix A System Prompts "convert conversational transcripts into structured narrative facts"
    Appendix A System Prompts our decision, our decision
    """
    from hindsight_memory.prompting.prompts import fact_extraction_prompt

    prompt = fact_extraction_prompt("Alice: I sailed {far}.", NOW, "a call about boats")

    assert_verbatim(prompt.user, EXTRACTION)
    assert "Alice: I sailed {far}." in prompt_text(prompt)
    assert "a call about boats" in prompt_text(prompt)


@pytest.mark.parametrize("missing", ["what", "when", "where", "who", "why"])
def test_all_five_dimensions_are_required(missing):
    """Appendix A System Prompts our decision"""
    from pydantic import ValidationError

    from hindsight_memory.prompting.schemas import ExtractedFact

    answer = extracted().model_dump()
    del answer[missing]

    with pytest.raises(ValidationError, match=missing):
        ExtractedFact.model_validate(answer)


def test_optional_fields_can_be_left_out():
    """Appendix A System Prompts Decided: kind, times, entities and causes."""
    from hindsight_memory.prompting.schemas import ExtractedFact

    required = {name: "x" for name in ("what", "when", "where", "who", "why")}

    for kind in ("event", "conversation"):
        fact = ExtractedFact.model_validate(required | {"fact_type": "world", "fact_kind": kind})
        assert fact.fact_kind == kind
        assert (fact.occurred_start, fact.occurred_end, fact.mentioned_at) == (None, None, None)
        assert (fact.entities, fact.causal_relations) == (None, None)


@pytest.mark.parametrize(
    ("query", "answer"),
    [("Who is reliable?", "Alice is."), ("What does {text} mean?", "It is a {query} slot.")],
)
def test_opinion_prompt_is_the_appendix_text(query, answer):
    """Braces in the question or the answer are only text.

    Appendix A System Prompts our decision
    """
    from hindsight_memory.prompting.prompts import opinion_formation_prompt

    prompt = opinion_formation_prompt(query, answer)

    before, rest = OPINION.split("{query}")
    between, after = rest.split("{text}")
    assert_verbatim(prompt.user, before + query + between + answer + after)


def test_reflect_forms_opinions_from_the_answer_it_gave():
    """Appendix A System Prompts "form new opinions from generated responses"; Front matter "maintains an explicit opinion network"."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.prompting.schemas import FormedOpinion, OpinionExtractionResponse

    opinion = FormedOpinion(opinion="I think Alice is reliable", confidence=0.8, reasoning="she delivers")
    model = extraction_model(
        extracted("Alice delivers on time"),
        text="Alice looks reliable to me.",
        OpinionExtractionResponse=OpinionExtractionResponse(opinions=[opinion]),
    )
    with make_memory(model) as memory:
        memory.set_profile(BANK, make_profile())
        memory.retain(BANK, talk("Bob: Alice delivers on time."))
        before = list(memory.list_opinions(BANK))
        reflection = memory.reflect(BANK, "Is Alice reliable?")
        after = list(memory.list_opinions(BANK))

    asked = [prompt.user for prompt in model.prompts if "Extract any NEW opinions" in prompt.user]
    assert len(asked) == 1
    assert "Is Alice reliable?" in asked[0]
    assert "Alice looks reliable to me." in asked[0]
    assert reflection.answer == "Alice looks reliable to me."
    assert before == []
    assert [fact.fact_id for fact in after] == [fact.fact_id for fact in reflection.new_opinions]
    assert len(after) == 1
    assert "I think Alice is reliable" in after[0].text
    assert after[0].network is Network.OPINION
    assert after[0].confidence == pytest.approx(0.8)


def test_disposition_reaches_the_reasoning():
    """Front matter "configurable disposition behavioral parameters into the reasoning process"."""
    from hindsight_memory.cara.verbalization import reflection_system_message
    from hindsight_memory.core.profile import BankProfile, Disposition

    messages = {
        reflection_system_message(
            BankProfile(name="Iris", background="", disposition=Disposition(*traits, bias_strength=0.2))
        )
        for traits in [(1, 3, 3), (5, 3, 3), (3, 1, 3), (3, 5, 3), (3, 3, 1), (3, 3, 5)]
    }

    assert len(messages) == 6


def test_observation_prompt_is_the_appendix_text():
    """Appendix A System Prompts our decision
    Appendix A System Prompts "Synthesize the facts into clear, objective observations"
    """
    from hindsight_memory.prompting.prompts import observation_prompt

    facts = [make_fact("Alice sailed to Oslo"), make_fact("Alice tunes pianos", axis(1))]

    prompt = observation_prompt("Alice", facts)

    assert plain(prompt.system) == plain(OBSERVATION_SYSTEM)
    assert_verbatim(prompt.user, OBSERVATION_START)
    assert_verbatim(prompt.user, OBSERVATION_TASK)
    user = plain(prompt.user)
    heading = user.casefold().index("facts about alice:")
    task = user.index("Your task:")
    assert user.index("generate a list of key observations.") < heading < task
    assert all(heading < user.index(fact.text) < task for fact in facts)


def test_observations_combine_facts_without_the_profile():
    """Appendix A System Prompts "from multiple underlying facts without behavioral profile influence"."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement
    from hindsight_memory.tempr.observations import ObservationWriter

    seen = "Alice is a sailor who tunes pianos"
    answer = ObservationExtractionResponse(observations=[ObservationStatement(observation=seen)])
    model = extraction_model(ObservationExtractionResponse=answer)
    facts = [
        make_fact("Alice sailed", entities=["Alice"]),
        make_fact("Alice tunes pianos", axis(1), entities=["Alice"]),
    ]
    store = fill_store(facts, entities=["Alice"])
    store.save_profile(BANK, make_profile("I grew up among marmots"))

    observations = ObservationWriter(store, model, FixedEmbedder(), lambda: NOW).refresh_entity(
        BANK, make_entity("Alice")
    )

    assert [(fact.text, fact.network) for fact in observations] == [(seen, Network.OBSERVATION)]
    (prompt,) = model.prompts
    assert all(fact.text in prompt.user for fact in facts)
    message = prompt_text(prompt)
    assert not [word for word in ("marmots", "Iris", "skeptic", "literal", "empath") if word in message]


# --- the experimental setup ---


def run_case(memory_model, answerer, *, budget=4096):
    """Run one question through a memory and return the verdicts, the judge and the store."""
    from hindsight_memory.evaluation import benchmark, datasets
    from hindsight_memory.official.prompting.schemas import Verdict
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    judge = ScriptedLanguageModel(
        text_answer="\\boxed{yes}", structured_answers={Verdict: Verdict(is_correct=True, explanation="same")}
    )
    session = datasets.BenchmarkSession(session_id="s1", transcript="Alice: I moved to Oslo.", held_at=NOW)
    question = datasets.BenchmarkQuestion(
        question_id="q1",
        question="Where did Alice move?",
        answer="Oslo",
        category="single-session-user",
        asked_at=NOW,
        is_unanswerable=False,
    )
    case = datasets.BenchmarkCase(case_id="c1", sessions=(session,), questions=(question,))
    store = StoreProbe(InProcessMemoryStore())
    with make_memory(memory_model, store) as memory:
        judged = benchmark.run_benchmark([case], benchmark.answer_with_memory(memory, budget, answerer), judge)
    return judged, judge, store


def test_one_model_extracts_and_answers():
    """Without a separate answerer the memory's model does both.

    §7.3 our decision
    §7.3 "both the memory stack (TEMPR and CARA) and the answer generation model"
    §7.3 "For the Hindsight (OSS-120B)"
    Baseline results "uses a smaller open-source 20B model"
    """
    model = extraction_model(extracted(), text="She moved to Oslo.")

    judged, judge, _ = run_case(model, None)

    assert [(answer.question_id, answer.category, answer.response, answer.is_correct) for answer in judged] == [
        ("q1", "single-session-user", "She moved to Oslo.", True)
    ]
    assert any("Extract facts from text" in prompt.user for prompt in model.prompts)
    assert any("Where did Alice move?" in prompt.user for prompt in model.prompts)
    assert len(judge.prompts) == 1


def test_memory_answer_and_judge_models_are_separate():
    """The answerer only answers over what the memory found, and the judge only judges.

    §7.3 "as the judge LLM"
    §7.3 "fact extraction, memory graph construction, and retrieval"
    §7.1.2 LoCoMo "only as the final answer generator over the retrieved memories"
    §7.3 "underlying memory architecture and the LLM-as-a-judge"
    Baseline results our decision
    """
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    memory_model = extraction_model(extracted("Alice moved to Oslo by ferry"), text="from the memory model")
    answerer = ScriptedLanguageModel(text_answer="from the answerer")

    judged, judge, _ = run_case(memory_model, answerer)

    assert [answer.response for answer in judged] == ["from the answerer"]
    assert len(answerer.prompts) == 1
    answer_prompt = prompt_text(answerer.prompts[0])
    assert "Where did Alice move?" in answer_prompt
    assert "Alice moved to Oslo by ferry" in answer_prompt
    assert any("Extract facts from text" in prompt.user for prompt in memory_model.prompts)
    assert len(judge.prompts) == 1
    assert "from the answerer" in prompt_text(judge.prompts[0])
    assert not any("from the answerer" in prompt_text(prompt) for prompt in memory_model.prompts)


def test_benchmark_banks_are_neutral_with_low_bias():
    """§7.3 "skepticism, literalism, and empathy all set to 3"; §7.3 "low bias strength (0.2)"."""
    from hindsight_memory.core.profile import Disposition
    from hindsight_memory.evaluation.benchmark import BENCHMARK_DISPOSITION

    neutral = Disposition(skepticism=3, literalism=3, empathy=3, bias_strength=0.2)

    _, _, store = run_case(extraction_model(extracted(), text="Oslo"), None)

    profiles = store.arguments("save_profile", 1, "profile")
    assert neutral == BENCHMARK_DISPOSITION
    assert profiles
    assert all(profile.disposition == neutral for profile in profiles)


@pytest.mark.parametrize(("budget", "count"), [(8192, 8), (4096, 4)])
def test_benchmark_budget_limits_what_the_answerer_reads(budget, count):
    """Twelve facts of a little over 1000 words: 8 fit in 8192 (LongMemEval) and 4 in 4096 (LoCoMo).

    §7.3 our decision
    §7.1.2 LoCoMo our decision
    """
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    facts = [extracted(f"marker{index}x" + " word" * 999, who="Alice", why="fun") for index in range(12)]
    answerer = ScriptedLanguageModel(text_answer="Oslo")

    run_case(extraction_model(*facts), answerer, budget=budget)

    (prompt,) = answerer.prompts
    assert sum(f"marker{index}x" in prompt_text(prompt) for index in range(12)) == count
