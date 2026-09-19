from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from database import get_db
from models import Agent, TokenUsage
from schemas import AgentUsageOut, UsageSummaryOut

router = APIRouter(prefix="/api/usage", tags=["usage"])


def _start_of_month() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


@router.get("/summary", response_model=UsageSummaryOut)
def usage_summary(db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)) -> UsageSummaryOut:
    since = _start_of_month()

    totals_by_agent = dict(
        db.execute(
            select(TokenUsage.agent_id, func.sum(TokenUsage.input_tokens + TokenUsage.output_tokens))
            .where(TokenUsage.tenant_id == user.tenant_id, TokenUsage.created_at >= since)
            .group_by(TokenUsage.agent_id)
        ).all()
    )

    agents = list(db.scalars(select(Agent).where(Agent.tenant_id == user.tenant_id)))
    agent_usage = [
        AgentUsageOut(agent_id=a.id, agent_name=a.name, tokens_this_month=int(totals_by_agent.get(a.id, 0) or 0))
        for a in agents
    ]

    return UsageSummaryOut(agents=agent_usage, total_tokens_this_month=sum(a.tokens_this_month for a in agent_usage))
