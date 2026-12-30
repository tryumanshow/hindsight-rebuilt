"""What the adapters share: the schema they send and how they read the reply."""

import json
import logging
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import MODEL_ATTEMPTS
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelResponseError

__all__ = ["ask_until_valid", "read_reply", "strict_schema", "warn_about_temperature"]


logger = logging.getLogger(__name__)


@checked
def read_reply[Schema: BaseModel](text: str, schema: type[Schema]) -> Schema:
    """Read an answer that should fit a schema.

    Some models write the same JSON once more into a field of it: `{"answer": "{\\"answer\\": \\"photography\\"}"}`.
    The inner value is taken then.

    Args:
        text: The JSON that the model wrote.
        schema: The pydantic model it must fit.

    Returns:
        The validated answer.

    Raises:
        ValueError: It is not JSON, or it does not fit.

    """
    return schema.model_validate_json(json.dumps(_unwrap(json.loads(text))))


def _unwrap(value: Any) -> Any:
    """Undo the second wrapping everywhere in an answer."""
    if isinstance(value, list):
        return [_unwrap(each) for each in value]
    if isinstance(value, dict):
        return {name: _unwrap(_open_field(name, inner)) for name, inner in value.items()}
    return value


def _open_field(name: str, value: Any) -> Any:
    """Take the value of a field out of a JSON object that was written into it as text."""
    if not isinstance(value, str) or not value.lstrip().startswith("{"):
        return value
    try:
        inner = json.loads(value)
    except ValueError:
        return value
    return _open_field(name, inner[name]) if name in inner else value


@checked
def strict_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """Write a JSON schema the way OpenAI's strict mode takes it.

    Args:
        schema: The pydantic model.

    Returns:
        Its schema, in which every object names all its fields as required and allows no others.

    """
    strict: dict[str, Any] = _make_strict(schema.model_json_schema())
    return strict


def _make_strict(node: Any) -> Any:
    """Make every object of a schema strict."""
    if isinstance(node, list):
        return [_make_strict(each) for each in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:  # nothing may stand beside a reference
        return {"$ref": node["$ref"]}
    strict = {key: _make_strict(value) for key, value in node.items() if key != "default"}
    if "properties" in node:
        fields = {name: _make_strict(field) for name, field in node["properties"].items()}
        strict |= {"properties": fields, "required": list(fields), "additionalProperties": False}
    return strict


@checked
def ask_until_valid[Schema: BaseModel](ask: Callable[[], str], schema: type[Schema]) -> Schema:
    """Ask again while the answer does not fit the schema.

    Args:
        ask: Asks once and returns the JSON of the answer.
        schema: The pydantic model the answer must fit.

    Returns:
        The validated answer.

    Raises:
        ModelResponseError: No answer fit the schema.

    """
    for attempt in range(1, MODEL_ATTEMPTS + 1):
        try:
            return read_reply(ask(), schema)
        except ValueError as error:
            # The message of a validation error quotes the answer, which may hold private memories.
            reason = f"{error.error_count()} fields are wrong" if isinstance(error, ValidationError) else str(error)
            if attempt == MODEL_ATTEMPTS:
                raise ModelResponseError(f"no {schema.__name__} after {attempt} attempts: {reason}") from None
    raise AssertionError("unreachable")


@checked
def warn_about_temperature(prompt: Prompt, model_name: str, has_warned: bool) -> bool:
    """Say once per model that it takes no temperature.

    Args:
        prompt: The request.
        model_name: The model.
        has_warned: Whether it has been said.

    Returns:
        Whether it has been said now.

    """
    if prompt.temperature is None or has_warned:
        return has_warned
    logger.warning("%s takes no temperature: %s is not sent", model_name, prompt.temperature)
    return True
