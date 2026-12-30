"""Cases of opinions, reflect and the judge."""

from inputs.writer import ANA, NOW, NUMBERS, OLD, axis, both, case, near, stored

FORM = "cara.opinions.form_opinions"
CANDIDATES = "cara.opinions.OpinionKeeper.find_candidates"


def opinion(id_, vector, names, confidence=0.6):
    return {
        "id": id_,
        "text": f"tag{id_} I think so",
        "vector": vector,
        "network": "opinion",
        "confidence": confidence,
        "entities": names,
        "mentioned_at": OLD,
    }


REINFORCE = "cara.opinions.OpinionKeeper.reinforce"
REFLECT = "engine.memory.HindsightMemory.reflect"


def write_opinions():
    """Write the cases of opinions."""
    views = [
        {
            "opinion": "tagremote I think remote work helps focus because there are fewer interruptions",
            "confidence": 0.8,
            "reasoning": "fewer interruptions",
        },
        {"opinion": "tagtea I believe tea is better than coffee", "confidence": 0.35, "reasoning": "taste"},
    ]
    case(
        "opinions-formed",
        FORM,
        {"query": "Is remote work good?", "answer": "I think it helps.", "opinions": views, "fidelity": "paper"},
        NUMBERS,
    )
    case(
        "opinions-formed-official",
        FORM,
        {
            "query": "Is remote work good?",
            "answer": "I think it helps.",
            "opinions": [
                *views,
                {"opinion": "The speaker believes that tea is better", "confidence": 0.6, "reasoning": "taste"},
                {"opinion": "They thinks walks help", "confidence": 0.7, "reasoning": "health"},
                {"opinion": "I think Alice is reliable", "confidence": 0.9, "reasoning": "on time"},
            ],
            "fidelity": "official",
        },
        NUMBERS,
    )
    case(
        "opinions-none",
        FORM,
        {"query": "When is lunch?", "answer": "At noon.", "opinions": [], "fidelity": "paper"},
    )
    news = {
        "id": "news",
        "text": "tagnews Lisbon opened a museum",
        "vector": axis(0),
        "network": "world",
        "entities": ["Lisbon"],
        "mentioned_at": NOW,
    }
    case(
        "candidates-by-entity",
        CANDIDATES,
        {"fact": news, "opinions": [opinion("shared", axis(1), ["Lisbon"]), opinion("other", axis(2), ["Osaka"])]},
    )
    case(
        "candidates-by-similarity",
        CANDIDATES,
        {
            "fact": news,
            "opinions": [
                opinion("shared", axis(1), ["Lisbon"]),
                opinion("alike", near(0.9, 2), ["Osaka"]),
                opinion("other", near(0.3, 3), ["Osaka"]),
            ],
        },
    )
    for name, start, assessment, revised, answer in [
        ("reinforce", 0.6, "reinforce", None, {"action": "update", "reasoning": "agrees", "new_confidence": 0.7}),
        ("weaken", 0.6, "weaken", None, {"action": "update", "reasoning": "doubts", "new_confidence": 0.5}),
        (
            "contradict",
            0.2,
            "contradict",
            "tagshared Now I think otherwise",
            {
                "action": "update",
                "reasoning": "refutes",
                "new_confidence": 0.1,
                "new_opinion_text": "tagshared Now I think otherwise",
            },
        ),
        ("clipped", 0.95, "reinforce", None, {"action": "update", "reasoning": "agrees", "new_confidence": 0.97}),
        ("neutral", 0.6, "neutral", None, {"action": "keep", "reasoning": "unrelated", "new_confidence": 0.6}),
    ]:
        case(
            f"opinion-{name}",
            REINFORCE,
            {
                "fact": news,
                "opinions": [opinion("shared", axis(1), ["Lisbon"], start)],
                "assessment": assessment,
                "revised": revised,
                "official_answer": answer,
            },
            NUMBERS,
        )


def write_reflect():
    """Write the cases of reflect."""
    memories = [
        stored("fact", "tagfact violin concert downtown", near(0.95, 1), entities=["Violin"]),
        stored("own", "tagown violin lesson I gave", near(0.8, 2), "experience"),
        stored("view", "tagview I think violin practice pays off", near(0.7, 3), "opinion"),
    ]
    ask = {
        "facts": memories,
        "profile": ANA,
        "query": "violin",
        "query_vector": axis(0),
        "answer": "I would practise the Violin daily.",
        "rerank": [["tagfact", 6.0], ["tagown", 3.0], ["tagview", 0.0]],
        "embed": [["tagnew", near(0.6, 4)]],
        "opinion_entities": ["Violin"],
        "opinions": [
            {"opinion": "tagnew I think daily Violin practice matters", "confidence": 1.0, "reasoning": "progress"}
        ],
    }
    case(
        "reflect-loop",
        REFLECT,
        {**ask, "show": ["answer", "calls", "in_prompt", "prompt_has", "opinions"]},
    )
    case("reflect-returns-opinions", REFLECT, {**ask, "show": ["answer", "returned_opinions"]})
    case(
        "reflect-stores-opinion",
        REFLECT,
        {**ask, "show": ["opinions", "recalled_later", "confidence"]},
        NUMBERS,
    )
    unsure = [{**ask["opinions"][0], "confidence": 0.65}]
    case(
        "reflect-stores-confidence",
        REFLECT,
        {**ask, "opinions": unsure, "show": ["confidence"]},
        NUMBERS,
    )
    case("reflect-without-opinion", REFLECT, {**ask, "opinions": [], "show": ["answer", "opinions"]})
    both("reflect-system-message", REFLECT, {**ask, "show": ["system_has"]})
    seen = stored("summary", "tagsummary violin facts in short", near(0.9, 5), "observation", entities=["Violin"])
    case("reflect-all-networks", REFLECT, {**ask, "facts": [*memories, seen], "show": ["in_prompt"]})
    for verdict in (True, False):
        case(
            f"judge-{str(verdict).lower()}",
            "evaluation.judging.judge_answer",
            {
                "question": "Where does Alice live?",
                "answer": "Lisbon",
                "response": "In Lisbon.",
                "category": "single-session-user",
                "verdict": verdict,
                "asked_at": NOW,
            },
            NUMBERS,
        )
