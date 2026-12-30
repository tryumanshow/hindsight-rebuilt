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
