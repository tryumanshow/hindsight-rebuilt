"""Cases of dispositions and backgrounds."""

from inputs.writer import ANA, both, case

PROFILE = "engine.memory.HindsightMemory.get_profile"
MERGE = "cara.backgrounds.merge_background"


def write_profiles():
    """Write the cases of profile."""
    for value in (0, 1, 2, 3, 4, 5, 6, 2.5):
        for trait in ("skepticism", "literalism", "empathy"):
            if value in (0, 1, 5, 6) or trait == "skepticism":
                traits = {"skepticism": 3, "literalism": 3, "empathy": 3, trait: value}
                case(f"trait-{trait}-{str(value).replace('.', '_')}", "core.profile.Disposition", traits)
    case("profile-round-trip", PROFILE, ANA)
    case("profile-default", PROFILE, {"name": "fresh-bank"})
    case("profile-with-bias", PROFILE, {**ANA, "show_bias": True})
    grid = [{"skepticism": s, "literalism": t, "empathy": e} for s in (1, 3, 5) for t in (1, 3, 5) for e in (1, 3, 5)]
    case("disposition-in-words", "cara.verbalization.describe_disposition", {"dispositions": grid})
    merge = {
        "background": "I was born in Texas.",
        "snippet": "You were born in Colorado and you like hiking.",
        "rewritten": "I was born in Colorado and I like hiking.",
        "merged": "I was born in Colorado. I like hiking.",
    }
    case("background-merge", MERGE, {**merge, "show": ["background"], "fidelity": "paper"})
    case(
        "background-merge-rules",
        MERGE,
        {
            **merge,
            "show": ["prompt"],
            "fidelity": "paper",
            "prompt_words": {
                "first_person": r"first[- ]person",
                "new_wins": r"conflict|contradict",
                "short": r"concise|characters",
            },
        },
    )
    both("background-first-person-step", MERGE, {**merge, "show": ["calls", "background"]})
