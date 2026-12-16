"""A small DeepEval arena metric with fixed A/B labels and genuine ties.

Native ArenaGEval cannot decode TIE and shuffles in its formatter. Its reason
rewriter is unnecessary with permanent A/B labels. This custom arena metric
uses the actual DeepEval case/model interfaces and its tracing hooks, while
the runner owns ordering, transport attempts and billing.
"""

import os

# A local-only evaluator must never load a dotenv or enable remote telemetry.
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
os.environ["DEEPEVAL_DISABLE_DOTENV"] = "1"
os.environ["DEEPEVAL_FILE_SYSTEM"] = "READ_ONLY"

from deepeval.metrics.base_metric import BaseArenaMetric
from deepeval.models import OpenRouterModel
from deepeval.test_case import ArenaTestCase, Contestant, LLMTestCase

from .data import canonical, strict_json
from .evaluation_schemas import Verdict
from .generation import call_once
from .judge_prompt import render_judge_prompt


def arena_case(prompt, facts, criteria, candidate_a, candidate_b):
    return ArenaTestCase(contestants=[
        Contestant(name=name, test_case=LLMTestCase(
            input=prompt, actual_output=text,
            context=[canonical({"reference_facts": facts, "evaluation_criteria": criteria})],
        )) for name, text in (("A", candidate_a), ("B", candidate_b))
    ])


def judge_prompt(instructions, case):
    contestants = {c.name: c.test_case for c in case.contestants}
    if set(contestants) != {"A", "B"} or len(case.contestants) != 2:
        raise ValueError("pairwise evaluation requires exactly A and B")
    a, b = contestants["A"], contestants["B"]
    if a.input != b.input or a.context != b.context:
        raise ValueError("candidates must share the neutral task and rubric")
    context = strict_json(a.context[0])
    if set(context) != {"reference_facts", "evaluation_criteria"}:
        raise ValueError("unexpected judge context")
    return render_judge_prompt(instructions, a.input, context["reference_facts"],
                               context["evaluation_criteria"], a.actual_output, b.actual_output)


class JudgeAttemptFailed(ValueError):
    """Raw transport evidence remains available on the adapter's result."""


class RecordedOpenRouterModel(OpenRouterModel):
    """Narrow single-dispatch adapter; SDK/DeepEval recovery never hides calls."""

    def __init__(self, client, item, start, secret):
        self.client, self.item, self.start, self.secret = client, item, start, secret
        super().__init__(model=item.requested_model, api_key=secret)
        self.result = None

    def load_model(self, async_mode=False):
        # DeepEval calls load_model during initialization; share the runner's
        # explicitly configured client instead of constructing an unused one.
        return self.client

    def generate(self, prompt, schema=None, **kwargs):
        if schema is not Verdict or prompt != self.item.body["messages"][0]["content"]:
            raise ValueError("metric request differs from its saved schedule")
        self.result = call_once(self.client, self.item, self.start, self.secret)
        if self.result.status != "success":
            raise JudgeAttemptFailed(self.result.status)
        verdict = Verdict.model_validate(strict_json(self.result.text))
        return verdict, self.result.actual_usd

    async def a_generate(self, prompt, schema=None, **kwargs):
        # The project runner is intentionally serial; no concurrent dispatch.
        return self.generate(prompt, schema=schema, **kwargs)


class PairwiseMetric(BaseArenaMetric):
    """Return A/B/TIE and an evidence-based reason, without extra model calls."""

    def __init__(self, model, instructions):
        self.model, self.instructions = model, instructions
        self.evaluation_model = model.get_model_name()
        self.async_mode = False
        self.verbose_mode = False
        self.winner = None
        self.verdict = None

    def measure(self, test_case, **kwargs):
        self.winner = self.verdict = self.reason = None
        self.success = False
        self.error = None
        self.evaluation_cost = None
        try:
            verdict, cost = self.model.generate(judge_prompt(self.instructions, test_case), schema=Verdict)
            self.verdict = Verdict.model_validate(verdict)
            self.winner, self.reason = self.verdict.winner, self.verdict.justification
            self.evaluation_cost = float(cost) if cost is not None else None
            self.success = True  # Valid evaluation, not a quality pass/fail threshold.
            return self.winner
        except Exception as exc:
            self.error = type(exc).__name__
            raise

    async def a_measure(self, test_case, **kwargs):
        return self.measure(test_case, **kwargs)

    def is_successful(self):
        return self.success

    @property
    def __name__(self):
        return "Rubric pairwise preference"
