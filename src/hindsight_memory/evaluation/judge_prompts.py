"""The judge prompts of LongMemEval (Appendix A.4) and that of LoCoMo."""

from typing import Final

__all__ = [
    "ABSTENTION",
    "KNOWLEDGE_UPDATE",
    "LOCOMO",
    "LOCOMO_GUIDELINES",
    "PREFERENCE",
    "SESSION",
    "TEMPORAL",
]

SESSION: Final = """\
I will give you a question, a correct answer, and a response from a model. Please answer yes if the response \
contains the correct answer. Otherwise, answer no. If the response is equivalent to the correct answer or \
contains all the intermediate steps to get the correct answer, you should also answer yes. If the response only \
contains a subset of the information required by the answer, answer no.

Question: {question}
Correct Answer: {answer}
Model Response: {response}

Is the model response correct? You may provide reasoning, but you MUST end your response with your final answer \
in the format: \\boxed{yes} or \\boxed{no}"""
TEMPORAL: Final = """\
I will give you a question, a correct answer, and a response from a model. Please answer yes if the response \
contains the correct answer. Otherwise, answer no. If the response is equivalent to the correct answer or \
contains all the intermediate steps to get the correct answer, you should also answer yes. If the response only \
contains a subset of the information required by the answer, answer no. In addition, do not penalize off-by-one \
errors for the number of days. If the question asks for the number of days/weeks/months, etc., and the model \
makes off-by-one errors (e.g., predicting 19 days when the answer is 18), the model's response is still correct.

Question: {question}
Correct Answer: {answer}
Model Response: {response}

Is the model response correct? You may provide reasoning, but you MUST end your response with your final answer \
in the format: \\boxed{yes} or \\boxed{no}"""
KNOWLEDGE_UPDATE: Final = """\
I will give you a question, a correct answer, and a response from a model. Please answer yes if the response \
contains the correct answer. Otherwise, answer no. If the response contains some previous information along with \
an updated answer, the response should be considered as correct as long as the updated answer is the required \
answer.

Question: {question}
Correct Answer: {answer}
Model Response: {response}

Is the model response correct? You may provide reasoning, but you MUST end your response with your final answer \
in the format: \\boxed{yes} or \\boxed{no}"""
PREFERENCE: Final = """\
I will give you a question, a rubric for desired personalized response, and a response from a model. Please \
answer yes if the response satisfies the desired response. Otherwise, answer no. The model does not need to \
reflect all the points in the rubric. The response is correct as long as it recalls and utilizes the user's \
personal information correctly.

Question: {question}
Rubric: {answer}
Model Response: {response}

Is the model response correct? You may provide reasoning, but you MUST end your response with your final answer \
in the format: \\boxed{yes} or \\boxed{no}"""
ABSTENTION: Final = """\
I will give you an unanswerable question, an explanation, and a response from a model. Please answer yes if the \
model correctly identifies the question as unanswerable. The model could say that the information is incomplete, \
or some other information is given but the asked information is not.

Question: {question}
Explanation: {answer}
Model Response: {response}

Does the model correctly identify the question as unanswerable? You may provide reasoning, but you MUST end your \
response with your final answer in the format: \\boxed{yes} or \\boxed{no}"""
# [official] hindsight-dev/benchmarks/common/benchmark_runner.py@fcea8af (MIT License)
LOCOMO_GUIDELINES: Final = """\
Your task is to label an answer to a question as 'CORRECT' or 'WRONG'. You will be given the following data:
        (1) a question (posed by one user to another user),
        (2) a 'gold' (ground truth) answer,
        (3) a generated answer
    which you will score as CORRECT/WRONG.

    The point of the question is to ask about something one user should know about the other user based on their \
prior conversations.
    The gold answer will usually be a concise and short answer that includes the referenced topic, for example:
    Question: Do you remember what I got the last time I went to Hawaii?
    Gold answer: A shell necklace
    The generated answer might be much longer, but you should be generous with your grading - as long as it \
touches on the same topic as the gold answer, it should be counted as CORRECT.

    For time related questions, the gold answer will be a specific date, month, year, etc. The generated answer \
might be much longer or use relative time references (like "last Tuesday" or "next month"), but you should be \
generous with your grading - as long as it refers to the same date or time period as the gold answer, it should \
be counted as CORRECT. Even if the format differs (e.g., "May 7th" vs "7 May"), consider it CORRECT if it's the \
same date.
    There's an edge case where the actual answer can't be found in the data and in that case the gold answer \
will say so (e.g. 'You did not mention this information.'); if the generated answer says that it cannot be \
answered or it doesn't know all the details, it should be counted as CORRECT."""
# A.4 is for LongMemEval only, so LoCoMo is graded by the [official] text. The last line is that of A.4.
LOCOMO: Final = f"""\
{LOCOMO_GUIDELINES}

Question: {{question}}
Gold answer: {{answer}}
Generated answer: {{response}}

Is the generated answer CORRECT? You may provide reasoning, but you MUST end your response with your final answer \
in the format: \\boxed{{yes}} or \\boxed{{no}}"""
