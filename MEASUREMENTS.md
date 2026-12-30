# Measurements

What was measured with a real model, and under which conditions. The page for a first look is [README.md](README.md).

The questions come from [LoCoMo](https://github.com/snap-research/locomo) (CC BY-NC 4.0). The data is not part of this
repository, and its questions are described here in our own words.

## LoCoMo, conversation `conv-30`, the first published version <a id="conv-30"></a>

Asked once on 2026-12-30, after the conditions were fixed: 81 questions, `claude-haiku-5-5` through Claude Code for the memory,
the answers and the grading, with the judge prompt that the authors' code uses for LoCoMo. 589 requests, none failed.

| Memory | Whole conversation | Difference |
| --- | --- | --- |
| 88.9% (72 of 81) | 93.8% (76 of 81) | -4.9, not statistically significant |

Six questions were right only with the whole conversation, two only with the memory. The authors' code was not run again beside
this measurement: the README shows its run of 2026-12-26 on the same questions, described below. The cause of the difference is
not known. The other runs below used earlier versions of this code.

The six that the memory missed: two about a photo, one that asks for a list (the memory gave only part of it), one that asks for a
date (the memory called it uncertain), one about how a business is doing now, and one that names an event in different words than
the conversation does.

**Version.** This run used the package as in commit [`2bf56f6`](https://github.com/tryumanshow/hindsight-rebuilt/commit/2bf56f6). A later fix changed how the facts
about an entity are divided when a summary request would pass 100,000 tokens (`request_tokens`). The requests of this run were not
kept, so we cannot count how many passed that limit. The five runs through the API described below kept theirs: none of their 1,002
summary requests did. The longest had 21,635 tokens on `conv-30` and 47,462 on the longer conversations.

Tokens were not counted in this run. A recall reads at most 4,096 tokens; the full conversation has about 12,700.

Our explanation of the lower score, which we have not tested: a conversation this short fits into the prompt completely, so a memory
can add little and can only lose details.

To measure again, which costs about $0.85, install with `uv sync --extra models`, get
[`locomo10.json`](https://github.com/snap-research/locomo) and set `MEASURE_ITEMS_DIR` to an output folder:

```bash
.venv/bin/python tools/measure/score_benchmark.py locomo locomo10.json --cases conv-30 --model claude-haiku-5-5
```

## Compared with the paper <a id="compared-with-the-paper"></a>

The paper's claim: “H INDSIGHT with OSS-20B achieves 83.6% overall accuracy, a +44.6 point gain over the Full-context OSS-20B
baseline (39.0%)”. That is on LongMemEval S, where a conversation has about 115,000 tokens. We could not run that setting, and none of
the paper's 55 result rows was measured under the paper's conditions.

On LoCoMo the paper scores 85.67% with GPT-OSS-120B on all conversations. That is not directly comparable with our numbers, which come
from another model and single conversations:

- Table 4 of the paper compares the memory with other memory systems on LoCoMo, but has no row for the full conversation in the
  prompt. We measured that comparison ourselves.
- LoCoMo conversations average 9,209 tokens according to the paper's Table 2.
- The paper gives two readings of its LoCoMo score. The introduction assigns 85.67% to the 20B model. Table 4 and the text below it
  assign 83.18% to 20B and 85.67% to 120B. We follow the table.
- A gain as large as the paper's could not show on `conv-30`, because the full conversation already scores 93.8.

## LoCoMo, conversation `conv-30`, first runs

81 questions, asked once from the memory and once with the whole conversation in the prompt. `claude-haiku-5-5` built the
memory, answered and graded, called through Claude Code. No request failed in either run. The code has changed since; its result is
above.

| Run | Judge prompt | Memory | Whole conversation | Difference |
| --- | --- | --- | --- | --- |
| first | the one the paper prints for LongMemEval | 81.5% | 86.4% | -4.9, not statistically significant |
| second | the one the authors' code uses for LoCoMo | 88.9% | 92.6% | -3.7, not statistically significant |

The judge prompt was changed after the first result was seen. The second one is more generous.

Five questions were right only with the whole conversation in the second run, and two only with the memory:

- One asks for the day on which a speaker opened a shop. The memory's answer names March 16, 2023, which is right, but then says
  that the date cannot be pinned down.
- One asks what keeps the same speaker confident about it. The answer lacks what she said: her successes and progress, a support
  system, and why she started. The first run got this one right. The memory of the second was not kept, so it is not known
  whether the fact was never stored or was stored and not used.
- In the other three the question does not match the source text: two name another speaker, one another internship.

The paper's LoCoMo table has no row for the whole conversation. Its gain over the whole conversation is on LongMemEval. So
this comparison is one that the paper does not make.

### The authors' code under the same conditions

The authors' code of the time of the paper, on the same conversation, with the same model, embeddings, reranker, judge prompt
and grading. Each way was asked once. Our values are those of the second run above.

| | Accuracy | Ours less theirs (95% interval) |
| --- | --- | --- |
| Authors' code, `reflect` (the way ours answers) | 87.7% | +1.2 (-6.2 to +8.7) |
| Authors' code, the way of their LoCoMo benchmark | 91.4% | -2.5 (-8.5 to +3.6) |

The rule was written before the first call: our implementation is ruled out as the cause only if ours is not more than 5
points worse, at the lower end of the interval. It is -6.2, so **the cause is not known yet**. With 81 questions the
interval could hardly have been narrower.

### Where the points are lost

An exploration, planned after the result was seen. The same 81 questions with other material in the prompt, graded by two
judges. The second judge is a model of another family that did not know which answer came from where.

| Material | Judge of the runs above | Second judge |
| --- | --- | --- |
| This memory | 88.9% | 80.2% |
| The whole conversation | 92.6% | 88.9% |
| The whole conversation, asked again | 90.1% | 88.9% |
| Only the marked evidence | 86.4% | 88.9% |
| A plain embedding search | 92.6% | 88.9% |
| Authors' code, `reflect` | 87.7% | 82.7% |

- Neither judge shows room above the whole conversation: the marked evidence alone does no better. By the rule we wrote before
  asking, the first judge says that there is hardly any (-6.2; -13.5 to 1.1) and the second leaves it open (0.0; -8.6 to 8.6).
- The second judge puts the memory 8.6 points under the plain search (0.7 to 16.6). The first finds no clear difference
  (3.7; -3.7 to 11.1). So it is not settled whether turning the conversation into facts does harm.
- Whether a fact was not stored or not found cannot be told: the measured memory was deleted.
- The second judge says of 20 of the 81 questions that the expected answer does not follow directly from the marked evidence.

## LoCoMo, later runs through the API

`claude-haiku-5-5` through the API built the memories, answered and graded, with the judge prompt that the authors' code uses for
LoCoMo. Every way was asked once. Intervals are 95%, paired by question. Tokens are the mean size of the request for the answer,
counted with `cl100k_base`. Some fixes to this code came after these runs and were not measured on these conversations.

### `conv-30`, 81 questions, before the changes below

| Code | Memory | Whole conversation | Difference |
| --- | --- | --- | --- |
| before the code was tidied | 81.5% | 91.4% | -9.9 (-16.5 to -3.2) |
| after | 80.2% | 90.1% | -9.9 (-18.9 to -0.9) |

The memory is below the whole conversation in both. We read its wrong answers: facts lost when they were stored, and days
counted twice when a fact still said "the day before". The paper asks for absolute dates and for every line to be covered, so
both were changed. On invented talks, wrong days went from 36 to 12 of 48, and lost details from 58 of 472 to 13 of 1,416.

### `conv-43`, 178 questions

| Way | Accuracy | Tokens |
| --- | --- | --- |
| this memory before the two changes | 77.0% | not counted |
| this memory | 77.0% | 5,481 |
| authors' code, `reflect` | 76.4% | 5,583 |
| authors' code, their scoring script | 82.6% | 22,241 |
| the whole conversation | 83.7% (80.3% when asked a second time) | 24,354 |

- **The two changes did not raise the score:** 0.0 (-3.9 to +3.9). They stay because the paper asks for them.
- **The memory is below the whole conversation:** -6.7 (-11.9 to -1.6).
- The authors' `reflect` less ours: -0.6 (-4.9 to +3.7), no difference that these questions can show.
- The authors' scoring script less ours: +5.6 (+1.0 to +10.3), and less the whole conversation: -1.1 (-5.6 to +3.3). It reads four
  times as much as ours and asks with another prompt, so this does not say what the difference comes from.
- From the 40th question on, the authors' code no longer rewrote its entity summaries, to stay within a spending limit. Its
  `reflect` does not read them.

### `conv-47`, 150 questions, one memory copied for every way <a id="conv-47"></a>

| What the answer reads | Accuracy | Tokens | Less the default | Less the whole conversation |
| --- | --- | --- | --- | --- |
| the default, as in the paper | 88.7% | 5,556 | | -1.3 (-7.2 to +4.5) |
| and summaries | 86.7% | 8,245 | -2.0 (-6.7 to +2.7) | -3.3 (-8.0 to +1.4) |
| and conversations | 88.0% | 12,836 | -0.7 (-5.4 to +4.1) | -2.0 (-5.9 to +1.9) |
| and both, `AUTHORS_SCORING_CONTEXT` | 90.0% | 16,266 | +1.3 (-2.8 to +5.5) | 0.0 (-4.1 to +4.1) |
| the whole conversation | 90.0% | 22,331 | | |

The comparison chosen beforehand was "both" less the default. Its interval contains 0, so **we cannot say that the option raises
the score**. It stays off by default.

## LongMemEval, the S setting

Only the whole conversation was measured. It scored 87.0%, over 29 random questions weighted by the share of each question
type. The limit set beforehand was 75%: above it the memory has too little room to win, so the memory was not measured and
has no LongMemEval score.

- The number is rough: five questions of each of the six types, less one of temporal reasoning that a spending cap of
  $2.55 left out (81.6% if it counts as wrong). None of them was an unanswerable one.
- The model read about 168,000 tokens per question.
- The questions come from the version of the data that its authors cleaned later. `claude-haiku-5-5` also graded, with the
  paper's judge prompts.

In the paper, the full conversation scored 39.0% with GPT-OSS-20B and 60.2% with GPT-4o, the latter taken from another report.

**Models.** The models also differ in how much text they accept and how well they read long texts. Artificial Analysis lists these context windows and scores for AA-LCR v1.1, its benchmark for reading long texts (seen on 2026-12-30):

| Model | Context window (tokens) | AA-LCR v1.1 |
|---|---|---|
| [gpt-oss-20b (High)](https://artificialanalysis.ai/models/gpt-oss-20b) | 131k | 34.7% |
| [gpt-oss-120b (High)](https://artificialanalysis.ai/models/gpt-oss-120b) | 131k | 52.0% |
| [GPT-4o (Nov '24)](https://artificialanalysis.ai/models/gpt-4o) | 128k | 49.3% |
| [Claude Haiku 5.5 (Max)](https://artificialanalysis.ai/models/claude-haiku-5-5) | 1M | 82.7% |

Our runs set no thinking level for Claude Haiku 5.5 and did not record which one was used, so its score in this table may not be that of our setting. The paper does not say which version of GPT-4o it means.

**Context size.** According to the paper, a LongMemEval S conversation has around 115,000 tokens. That almost fills the window of GPT-OSS and leaves Claude Haiku 5.5 plenty of room. This may be one more reason why the scores of the full conversation are so far apart; we did not test it. The LoCoMo conversation in our results has about 12,700 tokens and fits into all four models. Token counts differ between tokenizers.

**What we do not know.** We do not know whether the memory wins with the paper's model. We wanted to run GPT-OSS, but had neither access to a hosted service such as OpenRouter nor a GPU to serve it ourselves. Our guess is that a memory gains less with a model that reads long texts well. We did not check this by running the same questions on a weaker model, and it does not explain why the memory scored lower than the full conversation.

## An independent view

A second model was asked to accept that the paper's effect cannot be shown here. It refused, because it is not proven that
the code has no part in the result.
