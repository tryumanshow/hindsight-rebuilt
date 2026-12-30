"""What every group of cases needs: how inputs are read and how outputs are written."""

from datetime import UTC, datetime

DIM = 384
QUERY_FACT_TYPE = "world"


def when(text):
    return None if text is None else datetime.fromisoformat(text)


def pad(vector):
    return [float(x) for x in vector] + [0.0] * (DIM - len(vector))


def day(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.date().isoformat()


def instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.astimezone(UTC).isoformat(timespec="seconds") if value else None


def op(operations, name):
    """Enter a function under the name that the cases call it by."""

    def register(function):
        operations[name] = function
        return function

    return register
