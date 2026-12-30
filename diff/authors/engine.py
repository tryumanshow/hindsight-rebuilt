"""The official engine on a real database, started once."""

import os
import subprocess
import uuid
from typing import ClassVar

from authors.common import QUERY_FACT_TYPE, pad, when
from authors.fakes import FakeCrossEncoder, FakeEmbeddings, FakeModel, WordEncoding


class World:
    """The official MemoryEngine with fakes around it, started once."""

    engine = None
    error = None

    @classmethod
    async def get(cls):
        if cls.error:
            raise cls.error
        if cls.engine is None:
            try:
                await cls.start()
            except Exception as e:
                cls.error = e
                raise
        cls.embeddings.rules, cls.embeddings.events = [], []
        cls.cross_encoder.rules, cls.cross_encoder.documents = [], []
        cls.tasks.queue = []
        return cls

    @classmethod
    async def start(cls):
        from hindsight_api.engine import memory_engine
        from hindsight_api.engine.task_backend import TaskBackend

        class CapturedTasks(TaskBackend):
            """Keeps tasks until they are asked for."""

            queue: ClassVar[list] = []

            async def initialize(self):
                self._initialized = True

            async def submit_task(self, task_dict):
                self.queue.append(task_dict)

            async def shutdown(self):
                pass

            async def run(self):
                while self.queue:
                    await self._execute_task(self.queue.pop(0))

        memory_engine._TIKTOKEN_ENCODING = WordEncoding()
        cls.embeddings, cls.cross_encoder, cls.tasks = FakeEmbeddings(), FakeCrossEncoder(), CapturedTasks()
        engine = memory_engine.MemoryEngine(
            db_url=start_postgres(),
            memory_llm_provider="openai",
            memory_llm_api_key="none",
            memory_llm_model="fake",
            memory_llm_base_url="http://127.0.0.1:9/v1",
            embeddings=cls.embeddings,
            cross_encoder=cls.cross_encoder,
            pool_min_size=1,
            pool_max_size=20,
            task_backend=cls.tasks,
        )
        engine._llm_config = FakeModel()
        await engine.initialize()
        cls.engine, cls.pool = engine, engine._pool

    @classmethod
    def script(cls, answers):
        model = FakeModel(answers, cls.embeddings.events)
        cls.engine._llm_config = model
        return model


def start_postgres():
    data = "/tmp/pgdata"
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if not os.path.exists(data):
        subprocess.run(
            ["initdb", "-D", data, "-A", "trust", "--no-sync", "--locale=C.UTF-8", "-E", "UTF8"], check=True, **quiet
        )
        options = (
            "-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp -c fsync=off "
            "-c dynamic_shared_memory_type=mmap -c timezone=UTC"
        )
        subprocess.run(["pg_ctl", "-D", data, "-w", "-l", "/tmp/pg.log", "-o", options, "start"], check=True, **quiet)
    return "postgresql://postgres@127.0.0.1:5432/postgres"


def new_bank():
    return f"bank-{uuid.uuid4()}"


async def seed(world, bank, facts):
    """Puts facts in the bank as they are. Returns {our id: official id} and back."""
    ids = {}
    async with world.pool.acquire() as conn:
        await conn.execute("INSERT INTO banks (bank_id, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", bank)
        for fact in facts:
            start, end = [when(x) for x in fact.get("occurred") or (None, None)]
            said = when(fact.get("mentioned_at")) or start
            network = fact.get("network", QUERY_FACT_TYPE)
            confidence = fact.get("confidence", 0.5 if network == "opinion" else None)
            unit = await conn.fetchval(
                """INSERT INTO memory_units (bank_id, text, embedding, context, event_date, occurred_start,
                   occurred_end,
                   mentioned_at, fact_type, confidence_score)
                   VALUES ($1, $2, $3::vector, $4, $5, $6, $7, $8, $9, $10) RETURNING id""",
                bank,
                fact.get("text", fact["id"]),
                str(pad(fact.get("vector", [0, 1]))),
                fact.get("context") or None,
                start or said,
                start,
                end,
                said,
                network,
                confidence,
            )
            ids[fact["id"]] = str(unit)
            for name in fact.get("entities", []):
                entity = await conn.fetchval(
                    """INSERT INTO entities (bank_id, canonical_name, first_seen, last_seen, mention_count)
                       VALUES ($1, $2, $3, $3, 1) ON CONFLICT (bank_id, LOWER(canonical_name))
                       DO UPDATE SET last_seen = EXCLUDED.last_seen RETURNING id""",
                    bank,
                    name,
                    start or said,
                )
                await conn.execute("INSERT INTO unit_entities (unit_id, entity_id) VALUES ($1, $2)", unit, entity)
    return ids, {v: k for k, v in ids.items()}
