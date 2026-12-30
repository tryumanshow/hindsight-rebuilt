"""A chatbot that still knows you after a restart. An empty line ends the talk."""

from datetime import UTC, datetime
from pathlib import Path

from hindsight_memory import BankProfile, Conversation, load_bank, open_memory, save_bank
from hindsight_memory.adapters.ways import open_model
from hindsight_memory.core.contracts import Prompt

FILE = Path("me.bank")

model = open_model("claude-haiku-5-5", via="claude-code")
with open_memory(model) as memory:
    if FILE.exists():
        load_bank(memory.store, "me", FILE)
    else:
        memory.set_profile("me", BankProfile("Marvin"))

    talk: list[str] = []
    while question := input("You: "):
        # Before the answer: look up what matters for the question.
        found = memory.recall("me", question, token_budget=1000)
        known = "\n".join(one.fact.text for one in found)
        # Your own bot answers here. This one is a single request to the same model.
        system = (
            f"You are Marvin, a helpful assistant. Answer in one sentence.\nWhat you remember of the user:\n{known}"
        )
        answer = model.write_text(Prompt(system, "\n".join([*talk, f"User: {question}"])))
        print("Bot:", answer)
        talk += [f"User: {question}", f"Marvin: {answer}"]

    # After the talk: remember it, and keep the memory in a file.
    if talk:
        memory.retain("me", Conversation("\n".join(talk), datetime.now(UTC)))
        save_bank(memory.store, "me", FILE)
