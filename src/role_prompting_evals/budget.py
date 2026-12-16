"""Conservative reservations; gateway billing remains the source of actual cost."""

from .storage import project_prior


class BudgetBlocked(ValueError):
    pass


def check_budget(journal, config, reservation):
    prior = project_prior(journal.root, config.budget.prior_spend_usd)
    project = journal.costs(prior)
    stage = journal.costs(stage=config.stage)
    if project["unknown_cost_attempts"]:
        raise BudgetBlocked("unresolved billing/pending attempts require reconciliation before new calls: "
                            + ", ".join(project["unknown_cost_attempts"]))
    if project["accounted_usd"] + reservation + config.budget.headroom_usd >= config.budget.project_limit_usd:
        raise BudgetBlocked("next attempt would exhaust project allowance/headroom")
    if stage["accounted_usd"] + reservation >= config.budget.stage_limit_usd:
        raise BudgetBlocked("next attempt would exhaust stage allowance")
