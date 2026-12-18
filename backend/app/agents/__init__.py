from .analyst import AnalystAgent
from .execution import ExecutionAgent
from .manager import ManagerAgent
from .quality import QualityAgent
from .report import ReportAgent
from .research import ResearchAgent

# Display order on the dashboard. To add an agent: create a class, instantiate it here,
# and add its key to logic.ORDER so the orchestrator can route to it.
AGENTS = {
    a.key: a
    for a in (
        ManagerAgent(),
        ResearchAgent(),
        AnalystAgent(),
        ReportAgent(),
        QualityAgent(),
        ExecutionAgent(),
    )
}
