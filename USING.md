# Make it your own

English | [Korean](USING.ko.md)

How to call a model with an API key, connect the memory to your chatbot, keep it after a restart, and change its parts.
Install first, in your own project:

```sh
uv add "hindsight-memory[models] @ git+https://github.com/tryumanshow/hindsight-rebuilt"
```

To run the files in `examples` from a copy of this repository, use `uv sync --extra models` there instead.

## 1. Choose how to call the model <a id="models"></a>

`open_model(name, via=...)` in `hindsight_memory.adapters.ways` opens a Claude or GPT model in one of four ways:

| Call | Reads | Tested with the real model |
|---|---|---|
| `open_model("claude-haiku-5-5")`, the same as `via="anthropic"` | `ANTHROPIC_API_KEY` | not for this guide |
| `open_model("claude-haiku-5-5", via="claude-code")` | the sign-in of the `claude` command | yes, all examples below |
| `open_model("gpt-...")`, the same as `via="openai"` | `OPENAI_API_KEY` | not for this guide |
| `open_model("gpt-...", via="codex")` | the sign-in of the `codex` command | not for this guide |

- For an API, set its variable in the environment of the process and leave `via` out. Never write the key into the code.
- A name that starts with `gpt-` is a GPT model. Any other name is a Claude model.
- `claude-code` and `codex` use your personal subscription. They are for your own research only: a product, a service or other people's requests need an API key.
- The examples use `via="claude-code"`. To use an API key, delete that argument.
- For any other model, give `open_memory` your own object with two methods: `write_text(prompt)` returns text, and `write_structured(prompt, schema)` returns an object of the given pydantic class. `prompt` has the texts `system` and `user`. We have not measured the memory with other models.

## 2. Connect it to your chatbot

Look something up before every answer, and store the talk when it ends:

- `recall` returns the facts that fit the question. Put them into your bot's own prompt, as below.
- `reflect` writes the answer itself, with the bank's character and opinions. Use `memory.reflect("me", question).answer` if you do not need your own prompt.
- `retain` stores a conversation. It calls the model, so do it after the talk and not between two answers.

[`examples/chatbot.py`](examples/chatbot.py):

```python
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
```

We started it twice. The second start knows what was said in the first:

```text
$ .venv/bin/python examples/chatbot.py
You: Hi, I am Alice and I am allergic to peanuts.
Bot: Hi Alice, I've noted your peanut allergy and will keep it in mind when we talk about food or recipes.
You:
$ .venv/bin/python examples/chatbot.py
You: Which snack should I avoid?
Bot: Since you mentioned a peanut allergy, avoid snacks that contain peanuts or may have been made alongside them, such as peanut butter crackers, trail mix, and Snickers bars, and always check labels for "may contain peanuts" warnings.
You:
```

## 3. Give it to an agent, before and after every answer <a id="agent"></a>

[`examples/agent_memory.py`](examples/agent_memory.py) holds two functions that belong to no framework. Copy the file into your project:

```python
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
```

- Call `recall` before the answer and put its text into the prompt. It calls no language model. In a program that stays open, it took 0.3 seconds.
- Call `store` after the answer. It took about 20 seconds with `claude-haiku-5-5`, so run it in the background or in a queue. Store one turn at a time, because each call writes the whole file.
- The model also makes facts of turns that say little. After a question that got no real answer, our memory held "The user asked what breed their dog is". If such facts get in the way, store only the turns that are worth keeping.

### Claude Code hooks

[`examples/claude_code_hook.py`](examples/claude_code_hook.py) calls the two functions from [hooks](https://code.claude.com/docs/en/hooks). Copy it beside `agent_memory.py` in the root of your project, and add this to `.claude/settings.json` there:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "${CLAUDE_PROJECT_DIR}/.venv/bin/python",
            "args": ["${CLAUDE_PROJECT_DIR}/claude_code_hook.py", "before"],
            "timeout": 60
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "${CLAUDE_PROJECT_DIR}/.venv/bin/python",
            "args": ["${CLAUDE_PROJECT_DIR}/claude_code_hook.py", "after"]
          }
        ]
      }
    ]
  }
}
```

- **Before the answer,** `UserPromptSubmit` looks up the prompt and hands Claude what it found. This took 9 to 16 seconds on a busy laptop, because every hook is a new process that loads the local models. Claude waits for it. After the `timeout`, Claude Code goes on without the notes.
- **After the answer,** `Stop` starts a separate process and returns within 0.1 seconds. The turn was in the memory about 24 seconds later. A question asked before that does not see it yet.
- **If something fails,** Claude goes on without the memory, and the reason is in `.claude/memory/errors.log`.
- Everything you type and every last answer of Claude is stored in `.claude/memory`, as plain text. Add that folder to `.gitignore`, and do not use the hook where secrets are typed.
- It needs macOS or Linux. It uses your `claude` login, which is for personal research only. For anything else, choose an API model in `agent_memory.py`.
- There is no MCP server.

## 4. Keep the memory after a restart <a id="keep"></a>

**In a file.** Without a pool, the memory lives in the process. `save_bank` writes one bank to a file and `load_bank` reads it into a new process, as in the chatbot above. Load a file with the embedding model it was saved with. This suits one user and one process.

**In PostgreSQL.** Use this when several processes share the memory, or when nothing may be lost between two saves. Start a database that has the `vector` extension:

```sh
docker run -d --name hindsight-db -p 127.0.0.1:55432:5432 -v hindsight-data:/var/lib/postgresql/data \
  -e POSTGRES_HOST_AUTH_METHOD=trust pgvector/pgvector:pg17
export HINDSIGHT_DSN=postgresql://postgres@127.0.0.1:55432/postgres
```

`-v hindsight-data:...` keeps the data when the container is replaced; we checked this by replacing it once. `trust` asks for no password, so use it only on your own machine.

[`examples/in_postgres.py`](examples/in_postgres.py) gives a connection pool to `open_memory`, which creates the tables:

```python
"""Keep the memory in PostgreSQL. `tell` stores a talk, `ask` finds it again from another process."""

import os
import sys
from datetime import UTC, datetime

from psycopg_pool import ConnectionPool

from hindsight_memory import BankProfile, Conversation, open_memory
from hindsight_memory.adapters.ways import open_model

model = open_model("claude-haiku-5-5", via="claude-code")
limits = {"connect_timeout": 5, "options": "-c statement_timeout=30s"}
with ConnectionPool(os.environ["HINDSIGHT_DSN"], kwargs=limits, open=True) as pool, open_memory(model, pool) as memory:
    if sys.argv[1:] == ["tell"]:
        memory.set_profile("work", BankProfile("Marvin"))
        said = Conversation("Alice: I moved from Berlin to Lisbon.", datetime(2024, 3, 1, tzinfo=UTC))
        print("Stored facts:", len(memory.retain("work", said).facts))
    else:
        for found in memory.recall("work", "Where does Alice live?", token_budget=1000):
            print("Remembered:", found.fact.text)
```

`tell` stores a talk. `ask` runs in a new process and finds it. The model words the facts, so your lines will differ. This is the first one we got:

```text
$ .venv/bin/python examples/in_postgres.py tell
Stored facts: 2
$ .venv/bin/python examples/in_postgres.py ask
Remembered: Alice moved from Berlin to Lisbon, and Lisbon was her place of residence as of March 1, 2024.
```

Set both timeouts on the pool, as above. Otherwise a database that hangs holds up every call.

## 5. Change the parts

| What | Where | Values |
|---|---|---|
| Character | `BankProfile(name, Disposition(...), background)` | `skepticism`, `literalism` and `empathy` from 1 to 5, `bias_strength` from 0 to 1 |
| What an answer reads | `Settings(extra_context=ExtraContext(...))` | also entity summaries and the original conversations |
| Cost of summaries | `Settings(summaries=SummarySettings(...))` | `SummaryScope.NEW_FACTS` reads only the new facts of long entities |
| Which names are one entity | `Settings(entity_match_threshold=...)` | higher keeps similar names apart |
| Paper or authors' code | `Settings(fidelity=...)` | `Fidelity.PAPER` or `Fidelity.OFFICIAL` |
| Embedding model | `RecallTools(embedder=..., embedding_model=...)` | `SentenceEmbedder` with the name of a sentence-transformers model, or your own object with the same methods |
| Reranker | `RecallTools(reranker=...)` | `CrossEncoderReranker` with a model name, or your own object |

[`examples/own_parts.py`](examples/own_parts.py) changes the character, one setting and both local models:

```python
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
```

It prints a longer answer that begins:

```text
No, Alice shouldn't trust the seller on that claim alone. "Never in an accident" is an unverified statement from the person who benefits from the sale, and the mismatched door is physical evidence that contradicts it.
```

A database keeps the embedding model it was created with. To change the model, start with an empty database.

### Which names are one entity <a id="names"></a>

- Eq. 2 of the paper compares a name with every known entity. This code compares it only with entities whose names look alike, because otherwise unrelated names that were mentioned together became one.
- Two names of one thing stay separate, and their facts are not joined, if the names are less than half alike and neither contains all words of the other. "NYC" and "New York City" stay separate, and so do "Bob" and "Robert".
- Similar names can become one, for products ("Toyota Corolla" and "Toyota Corolla Hybrid") as well as people. "John Smith" and "Joan Smith", or "Maria Garcia" and "Mario Garcia", are taken for one person when they are mentioned within a day of each other, or at any time beside the same third name.
- A higher `entity_match_threshold` keeps more similar names apart. At 0.7, a match also requires a name they were both mentioned with.

### The cost of summaries <a id="summaries"></a>

Every new fact about an entity makes the model read all facts about it again, as Eq. 6 of the paper says. With `SummarySettings(scope=SummaryScope.NEW_FACTS)` it reads the last summary and the new facts once there are more than 100. That departs from the paper.

- We counted the tokens sent to summarize one person while 500 facts came in, 10 at a time, with a stub in place of the model: 440,850 by default and 56,850 with the option. We did not measure what the option does to the answers.
- What a summary leaves out does not come back until a fact is deleted.

### Let answers read the original conversations <a id="original-conversations"></a>

By default, an answer reads only what recall returns, as the paper describes. `AUTHORS_SCORING_CONTEXT` adds entity summaries (up to 2,048 tokens) and pieces of the conversations themselves (up to 8,192). The authors' script for scoring LoCoMo does the same, though the paper does not mention it. A score you get with this option is not a score of the paper's method.

- On `conv-47` it scored +1.3 (-2.8 to +5.5) against the default and read about three times as much. We cannot say that it raises the score. [All ways side by side](MEASUREMENTS.md#conv-47).
- Turn it on with `open_memory(model, settings=Settings(extra_context=AUTHORS_SCORING_CONTEXT))`, or with `--authors-context` for the `benchmark` command. [`examples/more_context.py`](examples/more_context.py) shows the difference without a real model.
- A bank keeps its conversations only while the option is on.

### The authors' code instead of the paper

`Settings(fidelity=Fidelity.OFFICIAL)` follows the authors' code where it differs from their paper. Do not open one database with both settings: they store different words for the keyword search. This mode does not stem words, treats the order in which things were said as the order in which they were stored, and never lets the model change the dispositions. So its links can differ from those of the authors' code.

## 6. The command line

It works on the database named by `HINDSIGHT_DSN`. `--claude-code` calls the local `claude` command instead of the API, for your own research only.

```sh
hindsight-memory retain work talk.txt --at 2024-03-01
hindsight-memory recall work "Where does Alice work?"
hindsight-memory reflect work "Should I ask Alice about search engines?"
```

`tools/measure/load.py` times a load on the PostgreSQL named by `PERF_PG_DSN`, without a model.

## 7. Before you rely on it

Read the [results](README.md#results) and the [limitations and open defects](README.md#limitations-and-open-defects) first. In our measurements the memory scored lower than putting the whole conversation into the prompt.

- <a id="dates"></a>Questions about part of a longer period, such as "the last week of March 2022", "the day before yesterday" or "two weeks from today", are left to the date model. A store without that model finds no period in them. A part that the rules do not know, such as "the first week of March 2022", is read as the whole month.
- An answer sees when a fact began, but not when it ended. It does not see the confidence of an opinion found in a conversation.
- The model sometimes lists an entity that its fact does not name. Observations sometimes state what the facts leave out.
- If a process dies while it summarizes an entity, another takes over only after the lease has run out.
