"""Calls of the adapters to real models."""

from example_calls.outside import VERDICT, client, date_model, embedder, once_loaded, openai_client, reranker
from example_calls.parts import NOW, Examples
from hindsight_memory.adapters.language_models import ClaudeCodeLanguageModel, ClaudeLanguageModel
from hindsight_memory.adapters.local_models import TiktokenCounter
from hindsight_memory.adapters.openai_models import CodexLanguageModel, OpenAILanguageModel
from hindsight_memory.core import config
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.official.prompting.schemas import Verdict

EXAMPLES: Examples = {
    "hindsight_memory.adapters.language_models.ClaudeLanguageModel": lambda: {
        "model_name": "claude",
        "client": client(),
    },
    "hindsight_memory.adapters.language_models.ClaudeLanguageModel.write_text": lambda: {
        "self": ClaudeLanguageModel("claude", client()),
        "prompt": Prompt("a", "b"),
    },
    "hindsight_memory.adapters.language_models.ClaudeLanguageModel.write_structured": lambda: {
        "self": ClaudeLanguageModel("claude", client()),
        "prompt": Prompt("a", "b"),
        "schema": Verdict,
    },
    "hindsight_memory.adapters.language_models.ClaudeCodeLanguageModel": lambda: {"model_name": "claude"},
    "hindsight_memory.adapters.language_models.ClaudeCodeLanguageModel.write_text": lambda: {
        "self": ClaudeCodeLanguageModel("claude"),
        "prompt": Prompt("a", "b"),
    },
    "hindsight_memory.adapters.language_models.ClaudeCodeLanguageModel.write_structured": lambda: {
        "self": ClaudeCodeLanguageModel("claude"),
        "prompt": Prompt("a", "b"),
        "schema": Verdict,
    },
    "hindsight_memory.adapters.openai_models.OpenAILanguageModel": lambda: {
        "model_name": "gpt",
        "client": openai_client(),
    },
    "hindsight_memory.adapters.openai_models.OpenAILanguageModel.write_text": lambda: {
        "self": OpenAILanguageModel("gpt", openai_client()),
        "prompt": Prompt("a", "b"),
    },
    "hindsight_memory.adapters.openai_models.OpenAILanguageModel.write_structured": lambda: {
        "self": OpenAILanguageModel("gpt", openai_client()),
        "prompt": Prompt("a", "b"),
        "schema": Verdict,
    },
    "hindsight_memory.adapters.openai_models.CodexLanguageModel": lambda: {"model_name": "gpt"},
    "hindsight_memory.adapters.openai_models.CodexLanguageModel.write_text": lambda: {
        "self": CodexLanguageModel("gpt"),
        "prompt": Prompt("a", "b"),
    },
    "hindsight_memory.adapters.openai_models.CodexLanguageModel.write_structured": lambda: {
        "self": CodexLanguageModel("gpt"),
        "prompt": Prompt("a", "b"),
        "schema": Verdict,
    },
    "hindsight_memory.adapters.ways.open_model": lambda: {"model_name": "gpt-x", "via": "codex"},
    "hindsight_memory.adapters.replies.read_reply": lambda: {"text": VERDICT, "schema": Verdict},
    "hindsight_memory.adapters.replies.ask_until_valid": lambda: {"ask": lambda: VERDICT, "schema": Verdict},
    "hindsight_memory.adapters.replies.strict_schema": lambda: {"schema": Verdict},
    "hindsight_memory.adapters.replies.warn_about_temperature": lambda: {
        "prompt": Prompt("a", "b", 0.5),
        "model_name": "gpt",
        "has_warned": True,
    },
    "hindsight_memory.adapters.local_models.SentenceEmbedder": lambda: once_loaded(
        embedder, model_name=config.EMBEDDING_MODEL
    ),
    "hindsight_memory.adapters.local_models.SentenceEmbedder.embed_texts": lambda: {
        "self": embedder(),
        "texts": ["Ann"],
    },
    "hindsight_memory.adapters.local_models.CrossEncoderReranker": lambda: once_loaded(
        reranker, model_name=config.RERANKER_MODEL
    ),
    "hindsight_memory.adapters.local_models.CrossEncoderReranker.score_texts": lambda: {
        "self": reranker(),
        "query": "Who?",
        "texts": ["Ann"],
    },
    "hindsight_memory.adapters.local_models.TranslatingDateRangeModel": lambda: once_loaded(
        date_model, model_name=config.TEMPORAL_FALLBACK_MODEL
    ),
    "hindsight_memory.adapters.local_models.TranslatingDateRangeModel.predict_range": lambda: {
        "self": date_model(),
        "query": "When?",
        "now": NOW,
    },
    "hindsight_memory.adapters.local_models.TiktokenCounter": lambda: {"encoding_name": "cl100k_base"},
    "hindsight_memory.adapters.local_models.TiktokenCounter.count_tokens": lambda: {
        "self": TiktokenCounter(),
        "text": "Ann",
    },
}
