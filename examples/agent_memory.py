"""Two functions for any agent: `recall` before an answer and `store` after it."""

from datetime import UTC, datetime
from pathlib import Path

from hindsight_memory import BankProfile, Conversation, HindsightMemory, load_bank, open_memory, save_bank
from hindsight_memory.adapters.ways import open_model

BANK = "agent"


def open_agent_memory(file: Path) -> HindsightMemory:
    """Open the memory that `store` keeps in a file. Choose your own model here."""
    memory = open_memory(open_model("claude-haiku-5-5", via="claude-code"))
    if file.exists():
        load_bank(memory.store, BANK, file)
    else:
        memory.set_profile(BANK, BankProfile("Assistant"))
    return memory


def recall(memory: HindsightMemory, question: str, token_budget: int = 1000) -> str:
    """Find what to put into the prompt. It calls no language model."""
    return "\n".join(f"- {found.fact.text}" for found in memory.recall(BANK, question, token_budget=token_budget))


def store(memory: HindsightMemory, question: str, answer: str, file: Path) -> None:
    """Remember one turn. It calls the language model several times, so do not let the user wait for it."""
    memory.retain(BANK, Conversation(f"User: {question}\nAssistant: {answer}", datetime.now(UTC)))
    save_bank(memory.store, BANK, file)
