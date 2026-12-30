"""Change the character, the settings and the local models."""

from datetime import UTC, datetime

from hindsight_memory import BankProfile, Conversation, Disposition, ExtraContext, RecallTools, Settings, open_memory
from hindsight_memory.adapters.local_models import CrossEncoderReranker, SentenceEmbedder, TiktokenCounter
from hindsight_memory.adapters.ways import open_model
from hindsight_memory.timeline.date_ranges import DateRangeParser

# Traits run from 1 to 5, and the bias strength from 0 to 1.
doubter = BankProfile(
    "Marvin", Disposition(skepticism=5, empathy=1, bias_strength=0.9), "I advise on buying used cars."
)
# An answer also reads the conversations that the facts came from, up to 2000 tokens.
settings = Settings(extra_context=ExtraContext(transcript_tokens=2000))
# Any sentence-transformers model by its name, or an object of your own with the same methods.
embedding_model = "sentence-transformers/all-MiniLM-L6-v2"
tools = RecallTools(
    embedder=SentenceEmbedder(embedding_model),
    reranker=CrossEncoderReranker("cross-encoder/ms-marco-TinyBERT-L2-v2"),
    token_counter=TiktokenCounter(),
    date_ranges=DateRangeParser(),
    clock=lambda: datetime.now(UTC),
    embedding_model=embedding_model,
)

with open_memory(open_model("claude-haiku-5-5", via="claude-code"), settings=settings, tools=tools) as memory:
    memory.set_profile("cars", doubter)
    said = "Alice: The seller says the car was never in an accident, but one door has another colour."
    memory.retain("cars", Conversation(said, datetime(2024, 3, 1, tzinfo=UTC)))
    print(memory.reflect("cars", "Should Alice trust the seller?").answer)
