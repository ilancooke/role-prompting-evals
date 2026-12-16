"""Pure judge payload rendering; planning never imports DeepEval or credentials."""

from .data import canonical


def render_judge_prompt(instructions, task, facts, criteria, candidate_a, candidate_b):
    return instructions + "\n\n" + canonical({
        "task": task, "reference_facts": facts, "evaluation_criteria": criteria,
        "A": candidate_a, "B": candidate_b,
    })
