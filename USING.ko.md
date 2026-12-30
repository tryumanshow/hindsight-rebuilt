# 내 것으로 바꿔 쓰기

[English](USING.md) | 한국어

API 키로 모델을 호출하고, 내 챗봇에 메모리를 연결하고, 다시 시작해도 기억을 유지하고, 구성 요소를 바꾸는 방법입니다.
먼저 내 프로젝트에서 설치합니다.

```sh
uv add "hindsight-memory[models] @ git+https://github.com/tryumanshow/hindsight-rebuilt"
```

레포를 받아서 `examples`의 파일을 실행하려면, 그 폴더에서 `uv sync --extra models`로 설치합니다.

## 1. 모델 호출 방식 고르기 <a id="models"></a>

`hindsight_memory.adapters.ways`의 `open_model(name, via=...)`로 Claude나 GPT 모델을 엽니다. 호출 방식은 네 가지입니다.

| 호출 | 읽는 값 | 실제 모델로 테스트했는지 |
|---|---|---|
| `open_model("claude-haiku-5-5")`, `via="anthropic"`과 같음 | `ANTHROPIC_API_KEY` | 이 문서에서는 안 함 |
| `open_model("claude-haiku-5-5", via="claude-code")` | `claude` 명령의 로그인 | 예, 아래 예제 전부 |
| `open_model("gpt-...")`, `via="openai"`와 같음 | `OPENAI_API_KEY` | 이 문서에서는 안 함 |
| `open_model("gpt-...", via="codex")` | `codex` 명령의 로그인 | 이 문서에서는 안 함 |

- API를 쓰려면 실행할 프로세스의 환경 변수에 키를 넣고 `via`를 생략합니다. 키를 코드에 적지 마세요.
- 이름이 `gpt-`로 시작하면 GPT 모델이고, 나머지는 Claude 모델입니다.
- `claude-code`와 `codex`는 개인 구독을 사용하므로 본인의 연구에만 써야 합니다. 제품이나 서비스, 다른 사람의 요청을 처리할 때는 API 키가 필요합니다.
- 예제는 `via="claude-code"`를 씁니다. API 키로 바꾸려면 이 인자를 지우면 됩니다.
- 다른 모델을 쓰려면 메서드 두 개가 있는 객체를 만들어 `open_memory`에 넘깁니다. `write_text(prompt)`는 글을 돌려주고, `write_structured(prompt, schema)`는 받은 pydantic 클래스의 객체를 돌려줍니다. `prompt`에는 `system`과 `user` 글이 있습니다. 다른 모델로는 측정하지 않았습니다.

## 2. 내 챗봇에 연결하기

답변하기 전에 기억을 찾고, 대화가 끝나면 저장합니다.

- `recall`은 질문에 맞는 사실을 돌려줍니다. 아래 예제처럼 챗봇의 프롬프트에 넣으면 됩니다.
- `reflect`는 메모리의 성격과 의견을 반영해 답변까지 작성합니다. 직접 만든 프롬프트가 필요 없으면 `memory.reflect("me", question).answer`를 씁니다.
- `retain`은 대화를 저장합니다. 모델을 호출하므로 답변 사이가 아니라 대화가 끝난 뒤에 실행합니다.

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
        memory.create_bank("me", BankProfile("Marvin"))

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

두 번 실행한 결과입니다. 두 번째 실행에서 첫 번째 대화의 내용을 기억합니다.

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

## 3. 에이전트의 답변 전후에 넣기 <a id="agent"></a>

[`examples/agent_memory.py`](examples/agent_memory.py)에는 특정 프레임워크에 묶이지 않는 함수 두 개가 있습니다. 이 파일을 내 프로젝트에 복사합니다.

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
        memory.create_bank(BANK, BankProfile("Assistant"))
    return memory


def recall(memory: HindsightMemory, question: str, token_budget: int = 1000) -> str:
    """Find what to put into the prompt. It calls no language model."""
    return "\n".join(f"- {found.fact.text}" for found in memory.recall(BANK, question, token_budget=token_budget))


def store(memory: HindsightMemory, question: str, answer: str, file: Path) -> None:
    """Remember one turn. It calls the language model several times, so do not let the user wait for it."""
    memory.retain(BANK, Conversation(f"User: {question}\nAssistant: {answer}", datetime.now(UTC)))
    save_bank(memory.store, BANK, file)
```

- 답변 전에 `recall`을 부르고, 돌려받은 글을 프롬프트에 넣습니다. 언어 모델은 호출하지 않습니다. 계속 켜져 있는 프로그램에서는 0.3초 걸렸습니다.
- 답변 후에 `store`를 부릅니다. `claude-haiku-5-5`로 20초쯤 걸렸으므로 백그라운드나 작업 큐에서 실행하세요. 부를 때마다 파일 전체를 쓰므로 한 번에 하나씩 저장해야 합니다.
- 모델은 별 내용이 없는 대화에서도 사실을 만듭니다. 제대로 답하지 않은 질문을 저장했더니 "The user asked what breed their dog is"라는 사실이 남았습니다. 이런 사실이 방해가 되면 남길 만한 대화만 저장하세요.

### Claude Code 훅

[`examples/claude_code_hook.py`](examples/claude_code_hook.py)는 이 두 함수를 [훅](https://code.claude.com/docs/en/hooks)에서 부릅니다. 내 프로젝트의 맨 위 폴더에 `agent_memory.py`와 나란히 복사하고, 그 프로젝트의 `.claude/settings.json`에 아래 내용을 넣습니다.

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

- **답변 전:** `UserPromptSubmit`이 질문으로 기억을 찾아 Claude에게 넘깁니다. 다른 작업이 많은 노트북에서 9~16초 걸렸습니다. 훅이 매번 새 프로세스로 시작해 로컬 모델을 불러오기 때문입니다. Claude는 그동안 기다립니다. `timeout`이 지나면 Claude Code는 기억 없이 진행합니다.
- **답변 후:** `Stop`은 별도의 프로세스를 띄우고 0.1초 안에 끝납니다. 대화는 24초쯤 뒤에 저장됐습니다. 그 전에 한 질문은 아직 그 대화를 찾지 못합니다.
- **실패하면:** Claude는 기억 없이 계속 진행하고, 까닭은 `.claude/memory/errors.log`에 남습니다.
- 입력한 글과 Claude의 마지막 답변이 모두 `.claude/memory`에 암호화 없이 저장됩니다. 이 폴더를 `.gitignore`에 넣고, 비밀번호나 키를 입력하는 곳에서는 이 훅을 쓰지 마세요.
- macOS나 Linux가 필요합니다. `claude` 로그인을 쓰는 방식은 개인 연구용입니다. 다른 용도라면 `agent_memory.py`에서 API 모델을 고르세요.
- MCP 서버는 없습니다.

## 4. 다시 시작해도 기억 유지하기 <a id="keep"></a>

**파일.** 연결 풀을 넘기지 않으면 기억은 프로세스 안에만 있습니다. 위의 챗봇처럼 `save_bank`로 뱅크 하나를 파일에 저장하고, 새 프로세스에서 `load_bank`로 불러옵니다. 저장할 때 쓴 임베딩 모델로 불러와야 합니다. 사용자와 프로세스가 하나일 때 알맞습니다.

**PostgreSQL.** 여러 프로세스가 기억을 함께 쓰거나, 저장하는 사이에 잃는 것이 없어야 할 때 씁니다. `vector` 확장이 있는 데이터베이스를 실행합니다.

```sh
docker run -d --name hindsight-db -p 127.0.0.1:55432:5432 -v hindsight-data:/var/lib/postgresql/data \
  -e POSTGRES_HOST_AUTH_METHOD=trust pgvector/pgvector:pg17
export HINDSIGHT_DSN=postgresql://postgres@127.0.0.1:55432/postgres
```

`-v hindsight-data:...`를 지정하면 컨테이너를 바꿔도 데이터가 남습니다. 컨테이너를 한 번 바꿔 확인했습니다. `trust`는 비밀번호를 묻지 않는 설정이므로 본인 컴퓨터에서만 쓰세요.

[`examples/in_postgres.py`](examples/in_postgres.py)는 `open_memory`에 연결 풀을 넘깁니다. 테이블도 이 함수가 만듭니다.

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
        memory.create_bank("work", BankProfile("Marvin"))
        said = Conversation("Alice: I moved from Berlin to Lisbon.", datetime(2024, 3, 1, tzinfo=UTC))
        print("Stored facts:", len(memory.retain("work", said).facts))
    else:
        for found in memory.recall("work", "Where does Alice live?", token_budget=1000):
            print("Remembered:", found.fact.text)
```

`tell`은 대화를 저장합니다. `ask`는 새 프로세스에서 그 내용을 찾습니다. 사실은 모델이 쓰므로 문장은 실행할 때마다 다릅니다. 아래는 우리가 얻은 출력의 첫 줄입니다.

```text
$ .venv/bin/python examples/in_postgres.py tell
Stored facts: 2
$ .venv/bin/python examples/in_postgres.py ask
Remembered: Alice moved from Berlin to Lisbon, and Lisbon was her place of residence as of March 1, 2024.
```

예제처럼 풀에 시간 제한을 둘 다 설정하세요. 설정하지 않으면 데이터베이스가 멈췄을 때 모든 호출이 함께 멈춥니다.

## 5. 구성 요소 바꾸기

| 항목 | 위치 | 값 |
|---|---|---|
| 성격 | `BankProfile(name, Disposition(...), background)` | `skepticism`, `literalism`, `empathy`는 1에서 5, `bias_strength`는 0에서 1 |
| 답변할 때 읽는 내용 | `Settings(extra_context=ExtraContext(...))` | 개체 요약과 대화 원문 추가 |
| 요약 비용 | `Settings(summaries=SummarySettings(...))` | `SummaryScope.NEW_FACTS`는 사실이 많은 개체에서 새 사실만 읽음 |
| 같은 개체로 볼 이름 | `Settings(entity_match_threshold=...)` | 높일수록 비슷한 이름을 따로 둠 |
| 논문 방식 또는 저자 코드 방식 | `Settings(fidelity=...)` | `Fidelity.PAPER` 또는 `Fidelity.OFFICIAL` |
| 임베딩 모델 | `RecallTools(embedder=..., embedding_model=...)` | sentence-transformers 모델 이름을 넣은 `SentenceEmbedder`, 또는 같은 메서드를 가진 직접 만든 객체 |
| 재정렬 모델 | `RecallTools(reranker=...)` | 모델 이름을 넣은 `CrossEncoderReranker`, 또는 직접 만든 객체 |

[`examples/own_parts.py`](examples/own_parts.py)는 성격과 설정 하나, 로컬 모델 두 개를 바꿉니다.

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

긴 답변이 출력되며, 앞부분은 다음과 같습니다.

```text
No, Alice shouldn't trust the seller on that claim alone. "Never in an accident" is an unverified statement from the person who benefits from the sale, and the mismatched door is physical evidence that contradicts it.
```

데이터베이스는 처음 만들 때 쓴 임베딩 모델에 고정됩니다. 모델을 바꾸려면 빈 데이터베이스로 시작하세요.

### 같은 대상으로 볼 이름의 기준 <a id="names"></a>

- 논문의 Eq. 2는 이름을 기존의 모든 개체와 비교합니다. 이 코드는 이름이 비슷한 개체하고만 비교합니다. 모든 개체와 비교하면 함께 언급되었을 뿐 관계없는 이름들이 하나로 합쳐졌기 때문입니다.
- 두 이름이 절반도 비슷하지 않고 한 이름의 단어가 모두 다른 이름에 들어 있지도 않으면, 같은 대상이어도 따로 남고 그 사실들은 서로 연결되지 않습니다. "NYC"와 "New York City", "Bob"과 "Robert"가 그렇습니다.
- 비슷한 이름은 하나로 합쳐질 때가 있습니다. 제품("Toyota Corolla"와 "Toyota Corolla Hybrid")도 사람도 그렇습니다. "John Smith"와 "Joan Smith", "Maria Garcia"와 "Mario Garcia"는 하루 안에 언급되면 한 사람으로 합쳐집니다. 시점과 상관없이 같은 다른 이름과 함께 언급되어도 합쳐집니다.
- `entity_match_threshold`를 높이면 비슷한 이름을 따로 두는 경우가 늘어납니다. 0.7로 올리면 함께 언급된 이름까지 겹쳐야 합쳐집니다.

### 요약에 드는 비용 <a id="summaries"></a>

논문의 Eq. 6대로, 개체에 새 사실이 생길 때마다 모델이 그 개체의 사실을 모두 다시 읽습니다. `SummarySettings(scope=SummaryScope.NEW_FACTS)`를 쓰면 사실이 100개를 넘은 뒤에는 이전 요약과 새 사실만 읽습니다. 논문과 다른 방식입니다.

- 가짜 모델(stub)을 쓰고 사실 500개를 10개씩 넣으면서 한 사람의 요약에 보낸 토큰을 셌습니다. 기본 설정은 440,850, 이 옵션은 56,850이었습니다. 답변에 어떤 영향을 주는지는 측정하지 않았습니다.
- 요약에서 한 번 빠진 내용은 사실을 지우기 전까지 돌아오지 않습니다.

### 답변할 때 대화 원문도 함께 읽기 <a id="original-conversations"></a>

기본 설정에서는 논문에 적힌 대로 기억에서 검색한 내용만 읽고 답합니다. `AUTHORS_SCORING_CONTEXT`를 켜면 개체 요약(최대 2,048 토큰)과 대화 원문 조각(최대 8,192 토큰)도 함께 읽습니다. 저자들이 LoCoMo 점수를 낼 때 쓴 스크립트가 이렇게 하지만 논문에는 나오지 않습니다. 이렇게 얻은 점수는 논문 방식의 점수가 아닙니다.

- `conv-47`에서 이 옵션의 점수는 기본보다 +1.3 (-2.8 ~ +5.5)이었고, 읽는 양은 세 배쯤 됩니다. 점수를 올린다고 말할 수 없습니다. [방식별 비교](MEASUREMENTS.md#conv-47)(영어).
- `open_memory(model, settings=Settings(extra_context=AUTHORS_SCORING_CONTEXT))`로 켭니다. `benchmark` 명령에서는 `--authors-context`를 씁니다. [`examples/more_context.py`](examples/more_context.py)를 실행하면 실제 모델 없이 차이를 볼 수 있습니다.
- 저장소는 이 옵션이 켜져 있는 동안에만 대화 원문을 보관합니다.

### 논문 대신 저자 코드 따르기

`Settings(fidelity=Fidelity.OFFICIAL)`은 저자 코드와 논문이 다른 부분에서 저자 코드를 따릅니다. 한 데이터베이스를 두 방식으로 열지 마세요. 키워드 검색용으로 저장하는 단어가 서로 다릅니다. 이 방식은 단어의 어미를 떼지 않고, 말한 순서를 저장한 순서로 간주하며, 모델이 성향을 바꾸지 못하게 합니다. 그래서 연결이 저자 코드와 다를 수 있습니다.

## 6. 명령줄에서 쓰기

`HINDSIGHT_DSN`이 가리키는 데이터베이스를 씁니다. `--claude-code`를 붙이면 API 대신 로컬의 `claude` 명령을 호출하며, 본인의 연구에만 써야 합니다.

```sh
hindsight-memory retain work talk.txt --at 2024-03-01
hindsight-memory recall work "Where does Alice work?"
hindsight-memory reflect work "Should I ask Alice about search engines?"
```

`tools/measure/load.py`는 `PERF_PG_DSN`이 가리키는 PostgreSQL 데이터베이스에서 모델 없이 부하를 측정합니다.

## 7. 쓰기 전에 알아 둘 점

먼저 [결과](README.ko.md#결과)와 [한계와 남은 결함](README.ko.md#한계와-남은-결함)을 읽어 주세요. 우리 측정에서 메모리의 점수는 대화 전체를 프롬프트에 넣었을 때보다 낮았습니다.

- <a id="dates"></a>"the last week of March 2022", "the day before yesterday", "two weeks from today"처럼 더 긴 시간 표현은 규칙이 아니라 날짜 모델이 처리합니다. 날짜 모델이 없으면 기간을 찾지 못합니다. "the first week of March 2022"처럼 규칙이 모르는 일부 표현은 그 달 전체로 해석합니다.
- 답변할 때 모델은 사실의 시작 시점은 보지만 종료 시점은 보지 못합니다. 대화에서 찾은 의견의 확신도도 보지 못합니다.
- 모델이 사실에 나오지 않는 개체를 적을 때가 있습니다. 요약에 사실에서 빠진 내용이 들어갈 때도 있습니다.
- 개체를 요약하던 프로세스가 죽으면, 그 프로세스의 점유 시간이 끝나야 다른 프로세스가 이어받습니다.
