"""Put the memory around your own function: look something up before the answer, store the turn after it."""

from datetime import UTC, datetime
from pathlib import Path

from hindsight_memory import BankProfile, Conversation, HindsightMemory, load_bank, open_memory, save_bank
from hindsight_memory.adapters.ways import open_model

FILE = Path("agent.bank")


def my_agent(prompt: str) -> str:
    """Your own code goes here. This stand-in only shows the beginning of what it was given."""
    print(prompt[:100], "...")
    return "I see."


def chat(memory: HindsightMemory, question: str) -> str:
    found = memory.recall("agent", question, token_budget=1000)
    notes = "\n".join(f"- {one.fact.text}" for one in found)
    answer = my_agent(f"{question}\nNotes:\n{notes}")
    memory.retain("agent", Conversation(f"User: {question}\nAssistant: {answer}", datetime.now(UTC)))
    save_bank(memory.store, "agent", FILE)
    return answer


with open_memory(open_model("claude-haiku-5-5", via="claude-code")) as memory:
    if FILE.exists():
        load_bank(memory.store, "agent", FILE)
    else:
        memory.set_profile("agent", BankProfile("Assistant"))
    chat(memory, "I have a border collie called Rex.")
    chat(memory, "What breed is my dog?")
