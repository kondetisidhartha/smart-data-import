"""The only place that talks to the language model."""

import json
import logging
from typing import Annotated

from fastapi import Depends
from openai import AsyncOpenAI, OpenAIError

from ..config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(Exception):
    """The service is down, not set up, or its free limit is reached."""


class LLM:
    def __init__(self, client: AsyncOpenAI, models: list[str]):
        self.client, self.models = client, models

    async def ask(self, instructions: str, text: str, schema: dict) -> dict:
        """Returns JSON. Tries the models one after another, as each has its own free limit."""
        problem = "no model"
        for model in self.models:
            try:
                response = await self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": text},
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {"name": "answer", "strict": True, "schema": schema},
                    },
                    temperature=0,
                    max_tokens=3000,
                )
                answer = json.loads(response.choices[0].message.content or "")
                if isinstance(answer, dict):
                    return answer
                problem = f"{model}: not an object"
            except (OpenAIError, ValueError, IndexError) as exc:
                problem = f"{model}: {type(exc).__name__}"
            logger.warning("The model did not answer. %s", problem)
        raise LLMUnavailableError(problem)


def get_llm(settings: Annotated[Settings, Depends(get_settings)]) -> LLM:
    client = AsyncOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key.get_secret_value(),
        timeout=settings.llm_timeout_seconds,
        max_retries=0,
    )
    return LLM(client, [name.strip() for name in settings.llm_model.split(",")])


def object_schema(**properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }
