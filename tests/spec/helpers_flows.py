"""Benchmark files in their published layout, and memories that run without weights or network."""

import json
import re
from datetime import UTC, datetime

NOW = datetime(2023, 6, 1, 12, 0, tzinfo=UTC)
WAIT_S = 30.0


def write_longmemeval(path, cases):
    """Write cases as LongMemEval does: parallel lists of dates, ids and sessions of turns."""
    rows = [
        {
            "question_id": case["id"],
            "question_type": case["type"],
            "question": case["question"],
            "answer": case["answer"],
            "question_date": "2023/05/30 (Tue) 23:40",
            "haystack_dates": [date for date, _ in case["sessions"]],
            "haystack_session_ids": [f"{case['id']}-s{i}" for i in range(len(case["sessions"]))],
            "haystack_sessions": [
                [{"role": "user", "content": said}, {"role": "assistant", "content": "Noted, thank you."}]
                for _, said in case["sessions"]
            ],
            "answer_session_ids": [f"{case['id']}-s0"],
        }
        for case in cases
    ]
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def write_locomo(path, sessions, questions):
    """Write one conversation as LoCoMo does: numbered session keys, each with its own date key."""
    conversation = {"speaker_a": "Alice", "speaker_b": "Bob"}
    for number, (date, said) in enumerate(sessions, start=1):
        conversation[f"session_{number}_date_time"] = date
        conversation[f"session_{number}"] = [
            {"speaker": "Alice", "dia_id": f"D{number}:1", "text": said},
            {"speaker": "Bob", "dia_id": f"D{number}:2", "text": "Good to hear."},
        ]
    row = {
        "sample_id": "conv-1",
        "conversation": conversation,
        "qa": [
            {"question": question, "answer": answer, "evidence": ["D1:1"], "category": category}
            for question, answer, category in questions
        ],
        "event_summary": {},
        "observation": {},
        "session_summary": {},
    }
    path.write_text(json.dumps([row]), encoding="utf-8")
    return path


def make_fact(what, entities, fact_type="world", causes=None, occurred=None):
    """Build one extracted fact with every field of the schema given."""
    from hindsight_memory.core.records import EntityType
    from hindsight_memory.prompting.schemas import ExtractedEntity, ExtractedFact

    return ExtractedFact(
        what=what,
        when="Saturday, May 20, 2023",
        where="Mountain View",
        who="Alice (the user)",
        why="It matters to Alice",
        fact_type=fact_type,
        fact_kind="conversation",
        occurred_start=occurred,
        occurred_end=occurred,
        mentioned_at=None,
        entities=[ExtractedEntity(text=name, entity_type=EntityType(kind)) for name, kind in entities],
        causal_relations=causes,
    )


def entity_kinds():
    """Name the entity types the scripts use."""
    from hindsight_memory.core.records import EntityType

    return EntityType.PERSON, EntityType.ORGANIZATION, EntityType.PRODUCT


def extraction_script(facts_by_phrase):
    """Answer an extraction request with the facts of every phrase its transcript holds."""
    from hindsight_memory.prompting.schemas import FactExtractionResponse

    def answer(prompt):
        asked = prompt.system + prompt.user
        return FactExtractionResponse(
            facts=[fact for phrase, facts in facts_by_phrase.items() if phrase in asked for fact in facts]
        )

    return answer


def make_model(facts_by_phrase, text_answer="", opinions=(), observe=None, assess=None):
    """Script one model for every role of the memory."""
    from hindsight_memory.prompting.schemas import (
        AssessmentResponse,
        FactExtractionResponse,
        ObservationExtractionResponse,
        ObservationStatement,
        OpinionExtractionResponse,
    )
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    def observations(prompt):
        said = observe(prompt) if observe else []
        return ObservationExtractionResponse(observations=[ObservationStatement(observation=text) for text in said])

    return ScriptedLanguageModel(
        text_answer=text_answer,
        structured_answers={
            FactExtractionResponse: extraction_script(facts_by_phrase),
            OpinionExtractionResponse: OpinionExtractionResponse(opinions=list(opinions)),
            ObservationExtractionResponse: observations,
            AssessmentResponse: assess or AssessmentResponse(assessments=[], revised_opinion=None),
        },
    )


def make_memory(store, model):
    """Build a memory on the stand-ins, with the clock stopped at NOW."""
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    tools = RecallTools(
        embedder=WordEmbedder(),
        reranker=OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: NOW,
    )
    return HindsightMemory(store, model, tools)


def retain_session(memory, bank_id, session):
    """Retain one benchmark session as one conversation."""
    from hindsight_memory.tempr.extraction import Conversation

    conversation = Conversation(transcript=session.transcript, mentioned_at=session.held_at, context="benchmark")
    return memory.retain(bank_id, conversation)


def observed_entity(prompt):
    """Read which entity an observation request is about, or None for any other request."""
    found = re.search(r"following facts about \W*(\w+)", prompt.user)
    return found.group(1) if found else None


def answer_prompts(model, question):
    """List the requests that ask for an answer, leaving out opinion formation."""
    return [p for p in model.prompts if question in p.user and "ANSWER PROVIDED" not in p.user]
