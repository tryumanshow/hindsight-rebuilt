"""Cases of retain."""

from inputs.writer import NOW, NUMBERS, OLD, axis, case, entities, fact, near

RETAIN = "engine.memory.HindsightMemory.retain"


def write_retain():
    """Write the cases of retain."""
    story = {
        "transcript": "Alice told me about her trip.",
        "mentioned_at": NOW,
        "context": "travel chat",
        "embed": [["tagtrip", axis(1)], ["tagphoto", [0, 0.8, 0.6]], ["tagjob", axis(3)]],
        "answer": [
            fact(
                "tagtrip",
                fact_kind="event",
                occurred_start="2024-03-01T00:00:00Z",
                occurred_end="2024-03-05T00:00:00Z",
                entities=entities("Alice Chen", "Lisbon"),
                causal_relations=[{"target_fact_index": 1, "relation_type": "causes", "strength": 1.0}],
            ),
            fact(
                "tagphoto",
                fact_kind="event",
                occurred_start="2023-01-10T00:00:00Z",
                occurred_end="2023-01-10T00:00:00Z",
                entities=entities("Lisbon"),
            ),
            fact("tagjob", kind="assistant", entities=entities("alice chen")),
        ],
    }
    case("retain-facts", RETAIN, {**story, "show": ["facts"]})
    case("retain-stages", RETAIN, {**story, "show": ["stages", "facts"]})
    pair = {
        **story,
        "answer": [
            fact(
                "tagtrip",
                fact_kind="event",
                occurred_start="2024-03-01T00:00:00Z",
                occurred_end="2024-03-01T00:00:00Z",
                entities=entities("Lisbon"),
                causal_relations=[{"target_fact_index": 1, "relation_type": "causes", "strength": 1.0}],
            ),
            fact(
                "tagphoto",
                fact_kind="event",
                occurred_start="2024-03-01T00:00:00Z",
                occurred_end="2024-03-01T00:00:00Z",
                entities=entities("Lisbon"),
            ),
        ],
    }
    case("retain-four-links", RETAIN, {**pair, "show": ["links"]})
    apart = [
        fact("tagtrip", fact_kind="event", occurred_start="2024-03-01T00:00:00Z", entities=entities("Lisbon")),
        fact("tagjob", fact_kind="event", occurred_start="2022-03-01T00:00:00Z", entities=entities("Osaka")),
    ]
    case("retain-unrelated-facts", RETAIN, {**story, "answer": apart, "show": ["links"]})
    twins = {**story, "embed": [["tagtrip", axis(1)], ["tagphoto", near(0.0, 1)]], "answer": pair["answer"]}
    case(
        "retain-near-duplicate",
        RETAIN,
        {
            **twins,
            "answer": [fact("tagphoto", "tagphoto told twice")],
            "facts": [
                {"id": "old", "text": "tagtrip told before", "vector": axis(1), "network": "world", "mentioned_at": NOW}
            ],
            "show": ["facts"],
        },
    )
    visits = [
        fact(
            f"tagvisit{i}",
            fact_kind="event",
            occurred_start=f"20{10 + i}-05-01T00:00:00Z",
            entities=entities("Alice Chen"),
        )
        for i in range(6)
    ]
    watch = {
        **story,
        "embed": [[f"tagvisit{i}", axis(i, 7)] for i in range(6)],
        "statements": ["Alice Chen travels every year."],
        "show": ["observations"],
    }
    case("observe-after-six-facts", RETAIN, {**watch, "answer": visits})
    case("observe-after-one-fact", RETAIN, {**watch, "answer": visits[:1]})
    case(
        "observe-summary",
        "tempr.observations.ObservationWriter.refresh_entity",
        {
            "entity": "Alice Chen",
            "statements": ["Alice Chen paints.", "Alice Chen lives in Lisbon."],
            "facts": [
                {"id": f"f{i}", "text": f"tag{i} Alice Chen paints picture {i}", "mentioned_at": OLD} for i in range(3)
            ],
        },
    )
    case(
        "observe-nothing-found",
        "tempr.observations.ObservationWriter.refresh_entity",
        {
            "entity": "Alice Chen",
            "statements": [],
            "facts": [{"id": "f0", "text": "tag0 Alice Chen was mentioned", "mentioned_at": OLD}],
        },
    )
    belief = {
        "id": "belief",
        "text": "tagbelief I think Lisbon is lovely",
        "vector": axis(5),
        "network": "opinion",
        "confidence": 0.6,
        "entities": ["Lisbon"],
        "mentioned_at": OLD,
    }
    case(
        "retain-moves-opinion",
        RETAIN,
        {
            **story,
            "answer": [fact("tagtrip", entities=entities("Lisbon"))],
            "facts": [belief],
            "assessment": "reinforce",
            "official_answer": {"action": "update", "reasoning": "agrees", "new_confidence": 0.75},
            "show": ["opinions"],
        },
        NUMBERS,
    )
    case(
        "retain-merges-background",
        RETAIN,
        {
            **story,
            "answer": [fact("tagjob")],
            "profile_background": "I was born in Texas.",
            "background": "You like hiking.",
            "rewritten": "I like hiking.",
            "merged": "I was born in Texas. I like hiking.",
            "show": ["background"],
        },
    )
