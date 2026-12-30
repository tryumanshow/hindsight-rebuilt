"""The stand-in models."""

import numpy as np

from hindsight_memory.core.contracts import Prompt
from hindsight_memory.prompting.schemas import FormedOpinion, OpinionExtractionResponse
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder

PROMPT = Prompt("", "ask")


def test_scripted_model_answers_by_schema_and_remembers() -> None:
    answer = OpinionExtractionResponse(opinions=[FormedOpinion(opinion="I", confidence=0.5, reasoning="")])
    model = ScriptedLanguageModel(lambda prompt: prompt.user.upper(), {OpinionExtractionResponse: lambda _: answer})
    assert model.write_text(PROMPT) == "ASK"
    assert model.write_structured(PROMPT, OpinionExtractionResponse) == answer
    assert ScriptedLanguageModel().write_structured(PROMPT, OpinionExtractionResponse).opinions == []
    assert model.prompts == (PROMPT, PROMPT)


def test_word_vectors_have_length_one_and_follow_shared_words() -> None:
    tea, more_tea, other, blank = WordEmbedder().embed_texts(["I like tea", "Tea I like", "cars", " "])
    assert tea @ more_tea > 0.99
    assert tea @ other < 0.5
    assert np.isclose(np.linalg.norm(blank), 1)


def test_reranker_and_counter() -> None:
    assert OverlapReranker().score_texts("red tea", ["Red car", "tea, red", ""]) == [0.5, 1.0, 0.0]
    assert WordCounter().count_tokens(" a b  c ") == 3
