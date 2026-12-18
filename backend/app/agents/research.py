from ..logic import mock_research_brief
from .base import AgentResult, BaseAgent

SYSTEM = """You are the Research Agent of an AI operations crew. You have NO internet access: use general business
knowledge plus the internal knowledge-base excerpts provided (earlier reports).

Write a concise research brief in Markdown with:
1. What the request needs to answer
2. Relevant KPIs / frameworks
3. Relevant lessons from the earlier reports (only if excerpts are provided)
4. Assumptions and limits
Never invent company-specific numbers."""


class ResearchAgent(BaseAgent):
    key = "research"
    name = "Research Agent"
    description = "Collects background knowledge, KPIs and lessons from earlier reports (ChromaDB knowledge base)."

    def run(self, ctx, subtask, state):
        prompt = state["prompt"]
        hits = ctx.vectors.query(prompt, n=3)
        ctx.log("research", f"Knowledge base returned {len(hits)} document(s)", subtask=subtask)
        excerpts = "\n\n".join(f"[{h['id']}]\n{h['text'][:1200]}" for h in hits) or "(none)"
        brief = ctx.llm.text(
            SYSTEM,
            f"User request:\n{prompt}\n\nYour instruction:\n{subtask.instruction}\n\nKnowledge-base excerpts:\n{excerpts}",
            mock=lambda: mock_research_brief(prompt, hits),
        )
        research = {"brief": brief, "sources": [h["id"] for h in hits]}
        return AgentResult(update={"research": research}, summary=brief[:300], output=research)
