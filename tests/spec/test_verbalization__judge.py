"""The LongMemEval judge prompts of Appendix A.4."""

import pytest
from helpers_verbalization import NOW, squash

ENDING = (
    " You may provide reasoning, but you MUST end your response with your final answer in the format: "
    "\\boxed{yes} or \\boxed{no}"
)
CONTAINS = (
    "I will give you a question, a correct answer, and a response from a model. Please answer yes if the "
    "response contains the correct answer. Otherwise, answer no. "
)
EQUIVALENT = (
    "If the response is equivalent to the correct answer or contains all the intermediate steps to get the "
    "correct answer, you should also answer yes. If the response only contains a subset of the information "
    "required by the answer, answer no. "
)
FIELDS = "Question: {question} Correct Answer: {answer} Model Response: {response} Is the model response correct?"
SESSION = CONTAINS + EQUIVALENT + FIELDS + ENDING
TEMPORAL = (
    CONTAINS
    + EQUIVALENT
    + "In addition, do not penalize off-by-one errors for the number of days. If the question asks for the "
    "number of days/weeks/months, etc., and the model makes off-by-one errors (e.g., predicting 19 days when "
    "the answer is 18), the model's response is still correct. " + FIELDS + ENDING
)
UPDATE = (
    CONTAINS + "If the response contains some previous information along with an updated answer, the response "
    "should be considered as correct as long as the updated answer is the required answer. " + FIELDS + ENDING
)
PREFERENCE = (
    "I will give you a question, a rubric for desired personalized response, and a response from a model. "
    "Please answer yes if the response satisfies the desired response. Otherwise, answer no. The model does "
    "not need to reflect all the points in the rubric. The response is correct as long as it recalls and "
    "utilizes the user's personal information correctly. Question: {question} Rubric: {answer} "
    "Model Response: {response} Is the model response correct?" + ENDING
)
ABSTENTION = (
    "I will give you an unanswerable question, an explanation, and a response from a model. Please answer yes "
    "if the model correctly identifies the question as unanswerable. The model could say that the information "
    "is incomplete, or some other information is given but the asked information is not. Question: {question} "
    "Explanation: {answer} Model Response: {response} Does the model correctly identify the question as "
    "unanswerable?" + ENDING
)
CASES = [
    ("single-session-user", False, SESSION),
    ("single-session-assistant", False, SESSION),
    ("multi-session", False, SESSION),
    ("temporal-reasoning", False, TEMPORAL),
    ("knowledge-update", False, UPDATE),
    ("single-session-preference", False, PREFERENCE),
    ("multi-session", True, ABSTENTION),
    ("temporal-reasoning", True, ABSTENTION),
]


def make_question(category="multi-session", is_unanswerable=False, question="How many cats?", answer="Three"):
    """Build a benchmark question."""
    from hindsight_memory.evaluation.datasets import BenchmarkQuestion

    return BenchmarkQuestion(
        question_id="q1",
        question=question,
        answer=answer,
        category=category,
        asked_at=NOW,
        is_unanswerable=is_unanswerable,
    )


@pytest.mark.parametrize(("category", "is_unanswerable", "template"), CASES)
def test_prompt_is_the_paper_text(category, is_unanswerable, template):
    r"""Each question type gets its own text, word for word, ending in \boxed (our decision).

    Appendix A.4 LongMemEval Judge Prompts "Different prompts are used for different question types"
    """
    from hindsight_memory.evaluation.judging import judge_prompt

    prompt = judge_prompt(make_question(category, is_unanswerable), "I think four")
    expected = template.replace("{question}", "How many cats?").replace("{answer}", "Three")
    assert squash(prompt.user) == expected.replace("{response}", "I think four")


@pytest.mark.parametrize(("category", "is_unanswerable", "_template"), CASES)
def test_judge_is_deterministic(category, is_unanswerable, _template):
    """The temperature is zero for every type. §7.1.2 LoCoMo "temperature set to 0.0"."""
    from hindsight_memory.evaluation.judging import judge_prompt

    assert judge_prompt(make_question(category, is_unanswerable), "Four").temperature == 0.0


def test_braces_in_the_texts_are_left_alone():
    """Text that looks like a placeholder is not filled in (our decision)."""
    from hindsight_memory.evaluation.judging import judge_prompt

    prompt = judge_prompt(make_question(question="Is {answer} set?", answer="{response} {x}"), "{question}")
    text = squash(prompt.user)
    assert "Question: Is {answer} set? Correct Answer: {response} {x} Model Response: {question} Is the" in text


@pytest.mark.parametrize(
    ("reply", "is_correct"),
    [
        ("\\boxed{yes}", True),
        ("\\boxed{no}", False),
        ("The answer is no longer three, yet it matches.\n\\boxed{yes}", True),
        ("Yes, the count is close, but it is wrong.\n\\boxed{no}\n", False),
        ("At first \\boxed{yes} seems right, but it is not. \\boxed{no}", False),
    ],
)
def test_final_box_is_the_verdict(reply, is_correct):
    """Reasoning is allowed and only the final box counts (our decision).

    §7.1.2 LoCoMo "as the judge LLM with temperature"
    """
    from hindsight_memory.evaluation.judging import judge_answer, judge_prompt
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    judge = ScriptedLanguageModel(reply)
    assert judge_answer(judge, make_question(), "Four") is is_correct
    assert judge.prompts == (judge_prompt(make_question(), "Four"),)
