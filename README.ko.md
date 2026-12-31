# hindsight-memory

[English](README.md) | 한국어

![논문 제목 카드](assets/card.png)

논문 "Hindsight is 20/20: Building Agent Memory that Retains, Recalls, and Reflects" ([arXiv 2512.12818](https://arxiv.org/abs/2512.12818))의 비공식 재구현입니다. [tryumanshow](https://github.com/tryumanshow)가 만들었습니다.

언어 모델 에이전트를 위한 메모리입니다. 에이전트가 들은 내용과 스스로 믿는 내용을 구분해 저장하고, 답변할 때는 둘을 함께 사용합니다.

## 결과

**대화 전체를 프롬프트에 넣는 방식보다 나은 점이 보이지 않았습니다.** 81문항에서 4.9점 낮았습니다. 95% 구간에 0이 들어 있어, 이 측정만으로는 어느 쪽이 더 좋은지 말할 수 없습니다.

| | 정확도 (%) | 대화 전체와의 차이 (95% 구간) |
|---|---|---|
| 프롬프트에 넣은 대화 전체 | 93.8 | |
| 이 메모리 | 88.9 | -4.9 (-11.9 ~ +2.0) |
| 저자 코드 | 87.7 | -6.2 (-13.5 ~ +1.2) |

- **모델:** 메모리 작성, 답변, 채점에 모두 Claude Haiku 5.5를 썼습니다. 논문은 GPT-OSS-20B, GPT-OSS-120B, Gemini-3 Pro를 썼고 채점은 GPT-OSS-120B가 했습니다. 이 모델들로는 측정하지 않았습니다. 모델의 능력과 채점하는 모델에 따라 결과가 달라질 수 있습니다.
- **측정 조건:** 긴 대화에 대한 질문을 모은 벤치마크 LoCoMo에서 대화 하나(`conv-30`)를 썼습니다. 모두 한 번씩만 측정했습니다. 저자 코드는 2026-12-26, 나머지 둘은 2026-12-30에 측정했습니다. 12월 30일 측정에는 이 코드의 [첫 공개 버전](MEASUREMENTS.md#conv-30)을 썼고, 그 뒤로 코드가 바뀌었습니다.
- **논문의 조건으로는 실행하지 못했습니다.** 논문은 LongMemEval에서 GPT-OSS-20B로 이득을 보고합니다. 메모리가 83.6%, 대화 전체가 39.0%입니다. 그 데이터셋의 대화는 약 115,000 토큰입니다. 여기서 쓴 대화는 약 12,700 토큰이라 프롬프트에 모두 들어갑니다.
- **더 긴 대화에서는 메모리가 뚜렷하게 낮았습니다.** `conv-43`(178문항)에서 메모리는 77.0, 대화 전체는 83.7로 차이는 -6.7(-11.9 ~ -1.6)입니다. `conv-47`(150문항)에서는 88.7 대 90.0으로 뚜렷한 차이가 없습니다. 두 대화에서 메모리가 읽은 토큰은 대화 전체의 4분의 1쯤입니다. 이 코드의 이전 버전으로 측정한 값입니다. 메모리의 점수가 더 낮은 이유는 모릅니다.

모든 측정 결과와 틀린 문항, 논문 수치와 어디까지 비교할 수 있는지는 [MEASUREMENTS.md](MEASUREMENTS.md)(영어)에 있습니다.

## 실행 방법

Python과 [uv](https://docs.astral.sh/uv/)가 필요합니다.

```bash
git clone https://github.com/tryumanshow/hindsight-rebuilt
cd hindsight-rebuilt
uv sync
```

### API 키 없이

모델 대신 미리 정해 둔 답변을 쓰는 예제입니다. 아래 코드를 레포 폴더에 `without_model.py`로 저장합니다.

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

실행:

```bash
.venv/bin/python without_model.py
```

출력:

```text
Remembered: Alice joined Google as a software engineer | When: March 2024 | Involving: Alice
Answered:   Alice works at Google.
```

### 실제 모델로

먼저 `uv sync --extra models`로 로컬 모델에 필요한 패키지를 설치합니다. 이 예제는 로그인한 `claude` 명령을 사용합니다. 처음 실행할 때 작은 로컬 모델 3개를 내려받습니다. 아래 코드를 `real_model.py`로 저장합니다.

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

실행:

```bash
.venv/bin/python real_model.py
```

출력:

```text
Remembered: Alice announced that she joined Google as an engineer. She made the statement with an exclamation mark, which signals enthusiasm about the new job. | When: Friday, March 1, 2024 (the day Alice made the statement; the joining happened on or before this date, and no exact joining date was given) | Where: Not specified. The employer is Google, but the text gives no office or location. | Involving: Alice (the speaker) announced her own new job at Google (ORGANIZATION) as an engineer. | The text gives no reason beyond the announcement itself. The exclamation mark suggests Alice is excited about the new position.
Answered:   Alice works at Google. She announced on March 1, 2024 that she had joined the company as an engineer, and she sounded excited about it. I don't have any details beyond that, like which office she's based in, and since that announcement was almost two years ago, she may have moved on to something else since then.
```

로그인을 쓰는 방식은 개인 연구용입니다. 제품이나 서비스에 쓰거나 다른 사람의 요청을 처리하려면 API 키가 필요합니다([약관](https://code.claude.com/docs/en/legal-and-compliance)). API 키를 쓰는 방법은 [USING.ko.md](USING.ko.md)에 있습니다.

## 내 코드에 넣기

레포를 받지 않아도 됩니다. 내 프로젝트에서 설치합니다.

```bash
uv add "hindsight-memory[models] @ git+https://github.com/tryumanshow/hindsight-rebuilt"
```

에이전트가 답변하기 전에 기억을 찾고, 답변한 뒤에 그 대화를 저장합니다. 아래 코드를 내 프로젝트에 `my_agent.py`로 저장합니다.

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

실행:

```bash
.venv/bin/python my_agent.py
```

에이전트가 받은 내용을 출력합니다. 두 번째 질문에는 개에 대한 기억이 함께 들어갑니다.

```text
I have a border collie called Rex.
Notes:
 ...
What breed is my dog?
Notes:
- The user stated that they have a border collie named Rex. The stateme ...
```

- **다시 시작해도 기억 유지하기:** 위 코드처럼 `save_bank`로 기억을 파일에 저장하고 `load_bank`로 다시 읽습니다. 여러 프로세스가 기억을 함께 쓴다면 [PostgreSQL을 사용합니다](USING.ko.md#keep).
- **내 모델 쓰기:** `open_model`에 다른 모델 이름이나 `via`를 넣습니다. `write_text`와 `write_structured` 메서드가 있는 객체를 직접 만들어 `open_memory`에 넘겨도 됩니다. [모델 호출 방식](USING.ko.md#models).
- **어떤 에이전트에나 쓰는 함수 두 개:** [`examples/agent_memory.py`](examples/agent_memory.py)에 답변 전에 부르는 `recall`과 답변 후에 부르는 `store`가 있습니다. `store`는 모델을 호출해 20초쯤 걸리므로, 사용자가 기다리지 않는 곳에서 실행하세요.
- **Claude Code:** [`examples/claude_code_hook.py`](examples/claude_code_hook.py)는 이 두 함수를 훅에서 부릅니다. 훅은 매번 새 프로세스로 시작해 로컬 모델을 불러오므로, 질문할 때마다 9~16초가 더 걸립니다. [설정 방법](USING.ko.md#agent). MCP 서버는 없습니다.

## 작동 방식

| 단계 | 하는 일 | 코드 | 테스트 |
|---|---|---|---|
| 사실 저장 (§4.1) | 모델이 대화를 사실 단위로 나눕니다. 각 사실은 그것만 읽어도 뜻이 통합니다. 사실마다 네트워크 4개, 즉 세계(world), 경험(experience), 의견(opinion), 관찰(observation) 가운데 하나에 저장합니다. | [`FactExtractor.extract_facts`](src/hindsight_memory/tempr/extraction.py#L90-L105) | [fact type selects the network](tests/spec/test_retrieval__extraction.py#L235-L248) |
| 사실 연결 (§4.1.4) | 같은 개체를 언급하거나, 시점이나 의미가 가깝거나, 원인과 결과 관계인 사실끼리 연결합니다. | [`entity_links`](src/hindsight_memory/graph/links.py#L16-L33) | [each kind of edge needs its reason](tests/spec/test_memory.py#L281-L294) |
| 검색 (§4.2) | 의미, 키워드, 그래프, 시간의 네 가지 검색을 동시에 실행합니다. 순위를 합쳐 재정렬한 뒤 토큰 예산에 맞춰 자릅니다. | [`fuse_rankings`](src/hindsight_memory/ranking/fusion.py#L14-L34) | [four lists are merged with k 60](tests/spec/test_retrieval.py#L552-L566) |
| 의견 갱신 (§5.5) | 새 사실이 들어오면 의견을 정해진 폭만큼 강화하거나 약화합니다. 모델은 둘 중 어느 쪽인지만 판단합니다. | [`update_confidence`](src/hindsight_memory/cara/opinions.py#L35-L50) | [example of opinion evolution](tests/spec/test_opinions__evidence.py#L356-L377) |
| 답변 (§5.4) | 메모리 뱅크의 성격은 시스템 메시지에 넣습니다. 답변은 의견을 추출하는 두 번째 요청에 넣습니다. | [`answer_query`](src/hindsight_memory/cara/reflection.py#L67-L91) | [the steps of reflect](tests/spec/test_memory.py#L433-L463) |

## 아키텍처

- **모듈러 모놀리스(modular monolith):** 내 프로세스 안에서 도는 라이브러리 하나이고, 단위마다 폴더가 따로 있습니다 ([`HindsightMemory`](src/hindsight_memory/engine/memory.py#L72-L442)).
- **포트와 어댑터(ports and adapters):** 방법을 담은 코드는 모델과 저장소의 규격만 알고, 실제 연결은 별도 클래스가 맡습니다 ([`MemoryStore`](src/hindsight_memory/store/contract.py#L414-L415), [`PostgresMemoryStore`](src/hindsight_memory/store/postgres.py#L73-L718)).
- **import 방향**은 왼쪽에서 오른쪽뿐이고 테스트로 확인합니다: `app`, `testing` → `adapters`, `official` → `evaluation` → `engine` → `tempr`, `cara` → `prompting`, `timeline`, `store` → `graph`, `ranking` → `core`. 저장소의 규격은 저장소 구현과 같은 폴더에 있습니다. 아래 이유는 설계를 확정한 뒤에 적었습니다.

| 선택 | 이유 | 고르지 않은 방법 | 대가 | 누구의 이유 |
|---|---|---|---|---|
| 사실, 연결, 벡터를 PostgreSQL 하나에, 또는 프로세스 안에 함께 둡니다. | 사실과 그 연결이 함께 저장되거나 아예 저장되지 않습니다. | 그래프 데이터베이스와 벡터 데이터베이스를 따로 두는 방법. | PostgreSQL에 `pgvector` 확장이 필요하고, 그래프 검색은 한 단계마다 데이터베이스를 다시 조회합니다. | 우리 |
| 사람과 사물의 요약은 뒤에서 따로 씁니다. | 대화를 저장할 때 요약이 끝나기를 기다리지 않아도 됩니다. | 저장이 끝나기 전에 요약까지 고치는 방법. | 저장한 직후에는 요약이 최신이 아닐 수 있습니다. | 논문 |
| 저자 코드가 다르게 하는 부분은 `official` 폴더에 모았습니다. | 기본 동작은 논문을 따르면서, 저자 방식으로도 실행할 수 있습니다. | 단계마다 스위치를 넣는 방법. | 일부 단계는 두 벌이라 둘 다 관리해야 합니다. | 우리 |

## 논문이 명확하지 않은 부분과 우리의 선택

| 논문 | 우리의 선택 | 이유 |
|---|---|---|
| 벤치마크의 토큰 예산이 `<add> tokens`로 비어 있습니다. | LoCoMo: 4,096 토큰, LongMemEval: 8,192 토큰. | 저자들의 벤치마크 코드가 쓰는 값입니다. |
| 의견을 한 번에 얼마나 조정하는지 값이 나와 있지 않습니다. | 0.15씩 조정합니다. 반대되는 근거에는 그 두 배를 적용합니다. | 논문의 예시에서 나온 값입니다. 예시는 0.70에서 0.85로, 다시 0.55로 바뀝니다. |
| 재정렬 모델의 점수만으로 순서를 정합니다. 저자 코드는 여기에 다른 점수 3개를 섞습니다. | 재정렬 모델의 점수만 씁니다. 점수를 섞는 방식은 `Fidelity.OFFICIAL`로 지원합니다. | 논문과 코드가 다르면 논문을 기본으로 삼습니다. |
| Eq. 2는 이름을 기존의 모든 개체와 비교합니다. 언제 새 이름으로 판단하는지는 나와 있지 않습니다. | 논문과 다릅니다. 절반 이상 비슷하거나, 한 이름의 단어가 모두 다른 이름에 들어 있을 때만 비교합니다. | 모든 개체와 비교했더니, 함께 언급되었을 뿐 관계없는 기관과 장소가 하나로 합쳐졌습니다. |

## 한계와 남은 결함

- 논문과 다른 점 3건(high 1, low 2)을 남은 결함으로 기록했고, 모두 실패하는 테스트로 확인했습니다. 기록은 [REPLICATION.md](REPLICATION.md#proven-defects-left-open-3)(영어)에 있습니다. 논문의 문장마다 어떻게 확인했는지는 [REPLICATION.md](REPLICATION.md)(영어)에 있습니다.
  - (high) **이름 비교:** 논문의 Eq. 2는 이름을 저장된 모든 개체와 비교합니다. 기본 설정은 절반 이상 비슷하거나, 한 이름의 단어가 모두 다른 이름에 들어 있을 때만 비교합니다. 모두 비교했더니 관계없는 기관과 장소가 하나로 합쳐져서 이렇게 두었습니다. 그래서 "NYC"와 "New York City"처럼 모양이 다른 이름은 같은 대상이어도 따로 저장되고, 관련된 사실이 서로 연결되지 않습니다. 검토 의견은 갈렸습니다. 한 번은 Eq. 2를 어긴 결함이라고 했고, 이후 두 번은 기록해 둔 차이로 인정했습니다.
  - (low) **채점 온도:** 논문은 temperature 0으로 채점합니다. 벤치마크는 OpenAI API에는 0을 보냅니다. Claude 모델과 `codex exec`는 temperature를 받지 않는데, 이 레포의 점수는 Claude가 채점했습니다. 그래서 같은 답을 다시 채점하면 점수가 조금 달라질 수 있습니다.
  - (low) **논문의 모델:** GPT-OSS는 OpenAI API 형식을 쓰는 서버에 연결해서 쓸 수 있습니다(`OPENAI_BASE_URL` 설정). 모델을 흉내 낸 서버로만 확인했고 실제 모델로는 실행하지 않았습니다. Gemini는 지원하지 않습니다. 그래서 이 레포의 점수로는 논문의 모델을 썼을 때의 결과를 알 수 없습니다.
- 실제 모델로 전체를 테스트한 뒤에 코드가 바뀌었습니다. Anthropic API, OpenAI API, `codex exec`로 호출하는 방식은 테스트하지 않았습니다. 많은 요청이 동시에 들어올 때의 동작도 테스트하지 않았습니다. 논문의 조건(LongMemEval, GPT-OSS)으로 실행하지 못했으므로, 그 조건에서 이득이 나오는지는 아직 모릅니다.
- "John Smith"와 "Joan Smith"처럼 비슷한 이름은 다른 사람이어도 하나로 합쳐질 수 있습니다. [기준 바꾸기](USING.ko.md#names).
- 자주 언급되는 개체는 비용이 많이 듭니다. 새 사실이 생길 때마다 모델이 그 개체의 사실을 모두 다시 읽기 때문입니다. [비용을 줄이는 옵션](USING.ko.md#summaries).
- 같은 대화를 두 번 저장하면 중복으로 들어갑니다. 연결이 끊겨 다시 보낸 경우에도 마찬가지입니다.
- "two weeks from today" 같은 일부 시간 표현은 날짜 모델이 있어야 찾습니다. [해당하는 표현](USING.ko.md#dates).
