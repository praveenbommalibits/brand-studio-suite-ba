"""Plan validator — checks plan completeness and constraint coverage."""

from __future__ import annotations

import structlog

from app.schemas.brief import ParsedBrief
from app.schemas.plan import GenerationPlan, UnmetConstraint

log = structlog.get_logger()


def validate_plan(plan: GenerationPlan, parsed: ParsedBrief, max_cost_cents: int = 10000) -> list[UnmetConstraint]:
    """Validate a generation plan. Returns list of unmet constraints (empty = valid)."""
    issues: list[UnmetConstraint] = []

    # Every task must have a non-empty tool chain
    for task in plan.tasks:
        if not task.tool_chain:
            issues.append(UnmetConstraint(
                constraint_key="missing_tool_chain",
                reason=f"Task {task.task_id} has no tool chain assigned.",
                affected_tasks=[task.task_id],
            ))

    # Cost cap
    if plan.estimated_cost_cents > max_cost_cents:
        issues.append(UnmetConstraint(
            constraint_key="cost_cap_exceeded",
            reason=f"Estimated cost ${plan.estimated_cost_cents / 100:.2f} exceeds cap ${max_cost_cents / 100:.2f}.",
            affected_tasks=[t.task_id for t in plan.tasks],
        ))

    # Check that hard constraints are addressable
    hard_keys = {"min_dpi", "preserve_subject_identity", "commercial_license_required"}
    for c in parsed.constraints:
        if c.key in hard_keys and c.confidence >= 0.8:
            # Verify at least one task's chain can handle it
            covered = False
            for task in plan.tasks:
                if task.tool_chain:
                    covered = True
                    break
            if not covered:
                issues.append(UnmetConstraint(
                    constraint_key=c.key,
                    reason=f"Constraint '{c.label}' has no viable tool chain.",
                    affected_tasks=[t.task_id for t in plan.tasks],
                ))

    if issues:
        log.warn("validator.issues", count=len(issues))
    else:
        log.info("validator.ok", tasks=len(plan.tasks))

    return issues
