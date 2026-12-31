# hindsight-memory

English | [Korean](README.ko.md)

![Title card of the paper](assets/card.png)

Unofficial implementation of "Hindsight is 20/20: Building Agent Memory that Retains, Recalls, and Reflects" ([arXiv 2512.12818](https://arxiv.org/abs/2512.12818)) by [tryumanshow](https://github.com/tryumanshow).

Memory for language model agents. It stores what the agent was told separately from what the agent believes, and answers from both.

## Results

**This memory showed no gain over putting the full conversation in the prompt.** It scored 4.9 points lower on 81 questions. The 95% interval contains 0, so this run cannot say which of the two is better.

| | Accuracy (%) | Difference to the full conversation (95% interval) |
|---|---|---|
| Full conversation in the prompt | 93.8 | |
| This memory | 88.9 | -4.9 (-11.9 to +2.0) |
| The authors' code | 87.7 | -6.2 (-13.5 to +1.2) |

- **Models:** we used Claude Haiku 5.5 for the memory, the answers and the grading. The paper uses GPT-OSS-20B, GPT-OSS-120B and Gemini-3 Pro, with GPT-OSS-120B as the judge. We measured none of these. How capable the model is, and which model grades, can affect the results.
- **Setup:** one conversation (`conv-30`) of LoCoMo, a benchmark of questions about long conversations. Each row was run once: the authors' code on 2026-12-26, the other two on 2026-12-30. The two runs of 2026-12-30 used [the first published version](MEASUREMENTS.md#conv-30) of this code, which has changed since.
- **The paper's setting was not run.** The paper reports its gain on LongMemEval with GPT-OSS-20B: 83.6% against 39.0% for the full conversation. Conversations there have about 115,000 tokens. The one here has about 12,700 and fits into the prompt.
- **On a longer conversation the memory was clearly worse.** On `conv-43` (178 questions) it scored 77.0 against 83.7, a difference of -6.7 (-11.9 to -1.6). On `conv-47` (150 questions) it scored 88.7 against 90.0, which is no clear difference. In both it read about a quarter of the tokens. These runs used earlier versions of this code. We do not know why the memory scores lower.

[MEASUREMENTS.md](MEASUREMENTS.md) has every run, the questions that were lost and how far these numbers can be compared with the paper's.

## Run it

You need Python and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/tryumanshow/hindsight-rebuilt
cd hindsight-rebuilt
uv sync
```

### Without an API key

Scripted replies take the place of the model. Save this as `without_model.py` in the repository root:

```python
"""Tell a memory something, find it again and ask about it."""

from datetime import UTC, datetime

from hindsight_memory import BankProfile, Conversation, HindsightMemory
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

# Stand-ins take the place of the models, so that this runs without a key or a network.
facts = FactExtractionResponse.model_validate(
    {
        "facts": [
            {
                "what": "Alice joined Google as a software engineer",
                "when": "March 2024",
                "where": "N/A",
                "who": "Alice",
                "why": "N/A",
                "fact_type": "world",
                "fact_kind": "conversation",
            }
        ]
    }
)
model = ScriptedLanguageModel("Alice works at Google.", {FactExtractionResponse: facts})
tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: datetime.now(UTC))

with HindsightMemory(InProcessMemoryStore(), model, tools) as memory:
    memory.create_bank("work", BankProfile("Marvin"))
    memory.retain("work", Conversation("Alice: I joined Google!", datetime(2024, 3, 1, tzinfo=UTC)))
    for found in memory.recall("work", "Where does Alice work?", token_budget=1000):
        print("Remembered:", found.fact.text)
    print("Answered:  ", memory.reflect("work", "Where does Alice work?").answer)
```

Run it:

```bash
.venv/bin/python without_model.py
```

It prints:

```text
Remembered: Alice joined Google as a software engineer | When: March 2024 | Involving: Alice
Answered:   Alice works at Google.
```

### With a real model

Install the packages for the local models with `uv sync --extra models`. This example uses your own login of the `claude` command. The first run downloads 3 small local models. Save this as `real_model.py`:

```python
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
```

Run it:

```bash
.venv/bin/python real_model.py
```

It prints:

```text
Remembered: Alice announced that she joined Google as an engineer. She made the statement with an exclamation mark, which signals enthusiasm about the new job. | When: Friday, March 1, 2024 (the day Alice made the statement; the joining happened on or before this date, and no exact joining date was given) | Where: Not specified. The employer is Google, but the text gives no office or location. | Involving: Alice (the speaker) announced her own new job at Google (ORGANIZATION) as an engineer. | The text gives no reason beyond the announcement itself. The exclamation mark suggests Alice is excited about the new position.
Answered:   Alice works at Google. She announced on March 1, 2024 that she had joined the company as an engineer, and she sounded excited about it. I don't have any details beyond that, like which office she's based in, and since that announcement was almost two years ago, she may have moved on to something else since then.
```

The login is for personal research only. A product, a service or requests from other people need an API key ([terms](https://code.claude.com/docs/en/legal-and-compliance)). [USING.md](USING.md) shows how to use one.

## Use it in your own code

You do not need a copy of this repository. In your own project:

```bash
uv add "hindsight-memory[models] @ git+https://github.com/tryumanshow/hindsight-rebuilt"
```

Look something up before your agent answers, and store the turn after it. Save this as `my_agent.py` in your project:

```python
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
        memory.create_bank("agent", BankProfile("Assistant"))
    chat(memory, "I have a border collie called Rex.")
    chat(memory, "What breed is my dog?")
```

Run it:

```bash
.venv/bin/python my_agent.py
```

It prints what your agent was given. The second question comes with a note about the dog:

```text
I have a border collie called Rex.
Notes:
 ...
What breed is my dog?
Notes:
- The user stated that they have a border collie named Rex. The stateme ...
```

- **Keep it after a restart:** `save_bank` writes the memory to a file and `load_bank` reads it back, as above. If several processes share the memory, [use PostgreSQL](USING.md#keep).
- **Your own model:** pass another name or `via` to `open_model`, or give `open_memory` your own object with the methods `write_text` and `write_structured`. [How to call a model](USING.md#models).
- **Two functions for any agent:** [`examples/agent_memory.py`](examples/agent_memory.py) has `recall` for before the answer and `store` for after it. `store` calls the model and takes about 20 seconds, so run it where nobody waits.
- **Claude Code:** [`examples/claude_code_hook.py`](examples/claude_code_hook.py) calls these two functions from hooks. The lookup adds 9 to 16 seconds to every prompt, because each hook starts a new process and loads the local models. [Setting it up](USING.md#agent). There is no MCP server.

## How it works

| Step | What the code does | Code | Test |
|---|---|---|---|
| Store facts (§4.1) | A model splits a conversation into self-contained facts. Each fact is stored in one of 4 networks: world, experience, opinion or observation. | [`FactExtractor.extract_facts`](src/hindsight_memory/tempr/extraction.py#L90-L105) | [fact type selects the network](tests/spec/test_retrieval__extraction.py#L235-L248) |
| Link facts (§4.1.4) | Facts are linked if they share an entity, are close in time or meaning, or if one causes the other. | [`entity_links`](src/hindsight_memory/graph/links.py#L16-L33) | [each kind of edge needs its reason](tests/spec/test_memory.py#L281-L294) |
| Search (§4.2) | Four searches run at once: by meaning, words, graph and time. Their rankings are merged, reranked and cut to a token budget. | [`fuse_rankings`](src/hindsight_memory/ranking/fusion.py#L14-L34) | [four lists are merged with k 60](tests/spec/test_retrieval.py#L552-L566) |
| Update opinions (§5.5) | New facts strengthen or weaken an opinion by a fixed step. The model only decides which of the two applies. | [`update_confidence`](src/hindsight_memory/cara/opinions.py#L35-L50) | [example of opinion evolution](tests/spec/test_opinions__evidence.py#L356-L377) |
| Answer (§5.4) | The profile of the memory goes into the system message. The answer goes into a second request, which extracts opinions from it. | [`answer_query`](src/hindsight_memory/cara/reflection.py#L67-L91) | [the steps of reflect](tests/spec/test_memory.py#L433-L463) |

## Architecture

- **Modular monolith:** one library that runs inside your process, with a folder for each part ([`HindsightMemory`](src/hindsight_memory/engine/memory.py#L72-L442)).
- **Ports and adapters:** the method knows only contracts for the models and the store, and separate classes fulfil them ([`MemoryStore`](src/hindsight_memory/store/contract.py#L425-L426), [`PostgresMemoryStore`](src/hindsight_memory/store/postgres.py#L73-L737)).
- **Direction of imports**, from left to right only, checked by a test: `app`, `testing` → `adapters`, `official` → `evaluation` → `engine` → `tempr`, `cara` → `prompting`, `timeline`, `store` → `graph`, `ranking` → `core`. The contract for stores is in the same folder as the stores. We wrote the reasons below down only after the design was fixed.

| Choice | Why | What we did not choose | What it costs | Whose reason |
|---|---|---|---|---|
| Facts, links and vectors share one PostgreSQL database, or stay in the process. | A fact and its links are saved together or not at all. | A graph database next to a vector database. | PostgreSQL needs the `pgvector` extension, and a graph search queries the database again at every step. | ours |
| Summaries of people and things are written in the background. | Storing a conversation does not have to wait for them. | Updating them before the store call returns. | Right after storing, a summary can be out of date. | the paper's |
| What the authors' code does differently is in one folder, `official`. | The default follows the paper, and you can still run the authors' way. | A switch inside each step. | Some steps exist twice, and both versions need upkeep. | ours |

## Where the paper is unclear, and what we chose

| The paper | Our choice | Why |
|---|---|---|
| The token budgets for the benchmarks are left as `<add> tokens`. | 4,096 tokens for LoCoMo, 8,192 for LongMemEval. | The authors' benchmark code uses these values. |
| The paper gives no value for how far an opinion moves at a time. | 0.15, and twice that for contradicting evidence. | The paper's worked example fixes it: 0.70 to 0.85 to 0.55. |
| Only the reranker's score decides the order. The authors' code blends it with 3 other scores. | Only the reranker. `Fidelity.OFFICIAL` enables the blend. | The paper is the default where paper and code differ. |
| Eq. 2 compares a name with every known entity. It does not say when a name counts as new. | This differs from the paper: names are compared only if they are half alike, or if one contains all words of the other. | When every entity was compared, a model run merged unrelated organisations and places that were only mentioned together. |

## Limitations and open defects

- 3 differences from the paper are recorded as open defects (1 high, 2 low), each with a failing test. [REPLICATION.md](REPLICATION.md#proven-defects-left-open-3) has the records. [REPLICATION.md](REPLICATION.md) lists how every statement of the paper was checked.
  - (high) **Names:** Eq. 2 of the paper compares a name with every stored entity. The default compares it only with names that are at least half alike, or where one name contains all words of the other. We keep it this way because comparing all of them merged unrelated organisations and places. For you: two names of one thing that look different, such as "NYC" and "New York City", stay separate, and facts about them are not linked. The reviews did not agree: one called this a defect against Eq. 2, two later ones accepted it as a recorded difference.
  - (low) **Grading temperature:** the paper grades answers at temperature 0. The benchmark sends 0 to the OpenAI API. Claude models and `codex exec` take no temperature, and Claude graded our scores. For you: grading the same answers again can give a slightly different score.
  - (low) **The paper's models:** GPT-OSS can be used through a server that speaks the OpenAI API (set `OPENAI_BASE_URL`). We tested this only against a stand-in server, never with the real model. Gemini is not supported. For you: our scores do not show what the method does with the paper's models.
- The code has changed since it was last tested in full with a real model. Calls through the Anthropic API, the OpenAI API and `codex exec` were not tested. Neither was the behavior under many requests at once. The paper's own setting (LongMemEval with GPT-OSS) was not run, so whether its gain appears there is still open.
- Similar names of different things can become one, such as "John Smith" and "Joan Smith". [Setting the limit](USING.md#names).
- An entity that is mentioned often gets expensive, because every new fact makes the model read all facts about it again. [A cheaper option](USING.md#summaries).
- Storing a conversation twice stores it twice, also when a retry follows a lost connection.
- Some time expressions, such as "two weeks from today", are found only with the date model. [Which ones](USING.md#dates).
