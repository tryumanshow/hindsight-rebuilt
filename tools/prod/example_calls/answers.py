"""Calls of what answers: opinions, reflection, prompts and judging."""

import json

import hindsight_memory as hm
from example_calls.parts import CASE, NOW, PROFILE, QUESTION, Examples, fact, filled, memory, model, opinion, write
from hindsight_memory.cara.opinions import JudgedOpinion, OpinionKeeper
from hindsight_memory.core.records import EntityType, RankedFact
from hindsight_memory.evaluation.benchmark import JudgedAnswer, answer_with_full_context
from hindsight_memory.evaluation.judging import judge_answer
from hindsight_memory.prompting.schemas import Assessment
from hindsight_memory.testing.fakes import WordEmbedder

EXAMPLES: Examples = {
    "hindsight_memory.cara.backgrounds.merge_background": lambda: {
        "model": model(),
        "background": "I am a robot",
        "snippet": "I sail",
    },
    "hindsight_memory.cara.opinions.OpinionKeeper": lambda: {
        "store": filled(),
        "model": model(),
        "embedder": WordEmbedder(4),
        "settings": hm.Settings(),
    },
    "hindsight_memory.cara.opinions.OpinionKeeper.find_candidates": lambda: {
        "self": OpinionKeeper(filled(), model(), WordEmbedder(4), hm.Settings()),
        "bank_id": "b",
        "fact": fact(),
    },
    "hindsight_memory.cara.opinions.JudgedOpinion": lambda: {
        "opinion": opinion(),
        "evidence": (fact(),),
        "change": lambda current: current,
    },
    "hindsight_memory.cara.opinions.OpinionKeeper.follow_changes": lambda: {
        "self": OpinionKeeper(filled(), model(), WordEmbedder(4), hm.Settings()),
        "bank_id": "b",
        "judged": [JudgedOpinion(opinion(), (fact(),), lambda current: current)],
    },
    "hindsight_memory.cara.opinions.OpinionKeeper.store_revised": lambda: {
        "self": OpinionKeeper(filled(), model(), WordEmbedder(4), hm.Settings()),
        "bank_id": "b",
        "judged": [JudgedOpinion(opinion(), (fact(),), lambda current: current)],
        "write": lambda revisions: len(revisions),
    },
    "hindsight_memory.cara.opinions.OpinionKeeper.judge": lambda: {
        "self": OpinionKeeper(filled(), model(), WordEmbedder(4), hm.Settings()),
        "bank_id": "b",
        "new_facts": [fact()],
    },
    "hindsight_memory.cara.opinions.OpinionKeeper.reinforce": lambda: {
        "self": OpinionKeeper(filled(), model(), WordEmbedder(4), hm.Settings()),
        "bank_id": "b",
        "new_facts": [fact()],
    },
    "hindsight_memory.cara.opinions.form_opinions": lambda: {
        "model": model(),
        "query": "Who?",
        "answer": "Ann",
    },
    "hindsight_memory.cara.opinions.update_confidence": lambda: {
        "confidence": 0.5,
        "assessment": Assessment.REINFORCE,
        "step": 0.1,
    },
    "hindsight_memory.cara.reflection.answer_query": lambda: {
        "model": model(),
        "profile": PROFILE,
        "query": "Who?",
        "facts": [RankedFact(fact(), 1.0)],
        "transcripts": ["Ann: I sail"],
    },
    "hindsight_memory.cara.reflection.reflection_prompt": lambda: {
        "profile": PROFILE,
        "query": "Who?",
        "facts": [RankedFact(fact(), 1.0)],
        "transcripts": ["Ann: I sail"],
    },
    "hindsight_memory.cara.verbalization.describe_disposition": lambda: {
        "disposition": PROFILE.disposition,
    },
    "hindsight_memory.cara.verbalization.reflection_system_message": lambda: {"profile": PROFILE},
    "hindsight_memory.evaluation.benchmark.JudgedAnswer": lambda: {
        "question_id": "q",
        "category": "a",
        "response": "Ann",
        "is_correct": True,
    },
    "hindsight_memory.evaluation.benchmark.answer_with_full_context": lambda: {"answerer": model()},
    "hindsight_memory.evaluation.benchmark.answer_with_memory": lambda: {
        "memory": memory(),
        "token_budget": 50,
        "answerer": model(),
    },
    "hindsight_memory.evaluation.benchmark.measure_accuracy": lambda: {"judged": [JudgedAnswer("q", "a", "Ann", True)]},
    "hindsight_memory.evaluation.benchmark.run_benchmark": lambda: {
        "cases": [CASE],
        "answer_case": answer_with_full_context(model()),
        "judge": model(),
        "keep": lambda _: None,
        "ask_judge": judge_answer,
    },
    "hindsight_memory.evaluation.datasets.BenchmarkCase": lambda: {
        "case_id": "c",
        "sessions": CASE.sessions,
        "questions": CASE.questions,
    },
    "hindsight_memory.evaluation.datasets.BenchmarkQuestion": lambda: {
        "question_id": "q",
        "question": "Who?",
        "answer": "Ann",
        "category": "a",
        "asked_at": NOW,
        "is_unanswerable": True,
    },
    "hindsight_memory.evaluation.datasets.BenchmarkSession": lambda: {
        "session_id": "s",
        "transcript": "Ann: hello",
        "held_at": NOW,
    },
    "hindsight_memory.evaluation.datasets.load_locomo": lambda: {"path": write(json.dumps([]))},
    "hindsight_memory.evaluation.datasets.load_longmemeval": lambda: {"path": write(json.dumps([]))},
    "hindsight_memory.evaluation.judging.judge_answer": lambda: {
        "judge": model(),
        "question": QUESTION,
        "response": "Ann",
    },
    "hindsight_memory.evaluation.judging.judge_prompt": lambda: {
        "question": QUESTION,
        "response": "Ann",
    },
    "hindsight_memory.prompting.prompts.assessment_prompt": lambda: {
        "opinion": opinion(),
        "evidence": [fact()],
        "character": "I am kind",
    },
    "hindsight_memory.prompting.prompts.background_merge_prompt": lambda: {
        "background": "a",
        "snippet": "b",
        "conflict_rule": "keep the new",
    },
    "hindsight_memory.prompting.prompts.fact_extraction_prompt": lambda: {
        "transcript": "Ann: hello",
        "mentioned_at": NOW,
        "context": "talk",
    },
    "hindsight_memory.prompting.prompts.first_person_prompt": lambda: {"snippet": "You sail"},
    "hindsight_memory.prompting.prompts.format_facts": lambda: {"facts": [fact()]},
    "hindsight_memory.prompting.prompts.observation_prompt": lambda: {
        "entity_name": "Ann",
        "facts": [fact()],
        "entity_type": EntityType.PERSON,
    },
    "hindsight_memory.prompting.prompts.opinion_formation_prompt": lambda: {
        "query": "Who?",
        "answer": "Ann",
    },
    "hindsight_memory.prompting.templates.fill_template": lambda: {"template": "a {b}", "parts": {"b": "c"}},
    "hindsight_memory.prompting.prompts.observation_request": lambda: {"entity_name": "Ann", "facts_text": "Ann sails"},
}
