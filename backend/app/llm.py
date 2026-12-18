"""Thin wrapper around the OpenAI API with a deterministic demo mode.

Every call site passes a `mock` callable. When OPENAI_API_KEY is not set the mock is
used, so the whole system can be explored without an API key. When the key is set the
real model is used and errors propagate (the task is marked failed and the error is logged).
"""
import logging
from functools import lru_cache
from typing import Callable

from .config import settings
from .logic import parse_json_loose

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self) -> None:
        self.enabled = bool(settings.openai_api_key)
        self.model = settings.openai_model
        self._client = None

    @property
    def mode(self) -> str:
        return f"openai:{self.model}" if self.enabled else "demo"

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI  # imported lazily so demo mode needs no OpenAI install

            self._client = OpenAI(api_key=settings.openai_api_key, timeout=90.0, max_retries=3)
        return self._client

    def _chat(self, system: str, user: str, json_mode: bool = False) -> str:
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        resp = self._get_client().chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **kwargs,
        )
        return resp.choices[0].message.content or ""

    def json(self, system: str, user: str, *, mock: Callable[[], dict]) -> dict:
        if not self.enabled:
            return mock()
        text = self._chat(system + "\n\nRespond with a single valid JSON object and nothing else.", user, json_mode=True)
        return parse_json_loose(text)

    def text(self, system: str, user: str, *, mock: Callable[[], str]) -> str:
        if not self.enabled:
            return mock()
        return self._chat(system, user).strip()


@lru_cache(maxsize=1)
def get_llm() -> LLMClient:
    return LLMClient()
