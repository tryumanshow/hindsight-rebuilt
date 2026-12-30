"""Remember a talk with a real model and ask about it. The model is reached by the sign-in of the `claude` command."""

from datetime import UTC, datetime

from hindsight_memory import BankProfile, Conversation, open_memory
from hindsight_memory.adapters.ways import open_model

# Other ways to a model: "anthropic" for Claude, "openai" or "codex" for GPT, as in open_model("gpt-4o-mini", "openai").
with open_memory(open_model("claude-haiku-5-5", via="claude-code")) as memory:
    memory.create_bank("work", BankProfile("Marvin"))
    memory.retain("work", Conversation("Alice: I joined Google as an engineer!", datetime(2024, 3, 1, tzinfo=UTC)))
    for found in memory.recall("work", "Where does Alice work?", token_budget=1000):
        print("Remembered:", found.fact.text)
    print("Answered:  ", memory.reflect("work", "Where does Alice work?").answer)
