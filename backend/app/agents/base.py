from dataclasses import dataclass, field

from ..models import Subtask
from .context import RunContext


@dataclass
class AgentResult:
    update: dict                      # merged into the LangGraph state
    summary: str                      # one-liner shown in the UI and passed to the next agent
    output: dict = field(default_factory=dict)  # stored on the subtask (defaults to `update`)


class BaseAgent:
    key: str = ""
    name: str = ""
    description: str = ""

    def run(self, ctx: RunContext, subtask: Subtask, state: dict) -> AgentResult:  # pragma: no cover
        raise NotImplementedError
