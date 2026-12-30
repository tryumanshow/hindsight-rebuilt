"""Cases of fact extraction."""

from inputs.writer import NOW, both, case, entities, fact

EXTRACT = "tempr.extraction.FactExtractor.extract_facts"


def write_extraction():
    """Write the cases of extraction."""
    talk = {
        "transcript": "Alice: My roommate Emily got married last week because she found the right person.",
        "mentioned_at": NOW,
        "context": "chat",
        "fidelity": "paper",
    }
    wedding = fact(
        "tagwedding",
        "tagwedding Emily, the roommate of Alice, got married",
        when="last week",
        who="Emily (roommate of Alice)",
        why="because she found the right person",
        fact_kind="event",
        occurred_start="2024-06-10T00:00:00Z",
        occurred_end="2024-06-16T00:00:00Z",
        entities=entities("Emily", "Alice"),
    )
    case(
        "extract-links-names",
        EXTRACT,
        {
            **talk,
            "answer": [wedding],
            "show": ["entity_names", "prompt"],
            "prompt_words": {
                "whole_text": "My roommate Emily got married last week because",
                "coreference": r"coreference|same (person|entity)",
            },
        },
    )
    case(
        "extract-absolute-dates",
        EXTRACT,
        {**talk, "answer": [wedding], "show": ["occurred", "prompt"], "prompt_words": {"date": "2024-06-19"}},
    )
    case(
        "extract-point-event",
        EXTRACT,
        {**talk, "answer": [{**wedding, "occurred_end": None}], "show": ["occurred"]},
    )
    case(
        "extract-participants",
        EXTRACT,
        {**talk, "answer": [wedding], "words": ["Emily (roommate of Alice)"], "show": ["contains"]},
    )
    case(
        "extract-reasons",
        EXTRACT,
        {**talk, "answer": [wedding], "words": ["because she found the right person"], "show": ["contains"]},
    )
    kinds = [fact("tagworld"), fact("tagown", kind="assistant"), fact("tagview", kind="opinion")]
    case("extract-networks", EXTRACT, {**talk, "answer": kinds, "show": ["tags", "networks"]})
    case(
        "extract-entity-types",
        EXTRACT,
        {
            **talk,
            "answer": [
                fact(
                    "tagx",
                    entities=[
                        *entities("Emily"),
                        *entities("Google", kind="ORGANIZATION"),
                        *entities("Paris", kind="LOCATION"),
                    ],
                )
            ],
            "show": ["entities"],
        },
    )
    case(
        "extract-times-of-two-facts",
        EXTRACT,
        {**talk, "answer": [wedding, {**wedding, "what": "tagparty Emily had a party"}], "show": ["times"]},
    )
    both(
        "extract-long-conversation",
        EXTRACT,
        {**talk, "repeat": 120, "answer": [fact("tagx")], "show": ["calls"]},
    )
    case(
        "extract-short-conversation",
        EXTRACT,
        {**talk, "answer": [fact("tagx"), fact("tagy")], "show": ["calls", "tags"]},
    )
