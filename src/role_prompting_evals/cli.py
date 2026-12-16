"""Local generation planning, explicitly opted-in execution and accounting."""

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

from pydantic import ValidationError
import yaml

from .data import file_digest, load_config, load_tasks
from .generation import execute, make_manifest, plan_report, reconcile, stringify_costs
from .planning import build_schedule
from .schemas import decimal_value
from .storage import Journal, project_prior, read_manifest


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="dry-run by default; never calls judges")
    generate.add_argument("--dataset", type=Path, default=Path("datasets/benchmark.jsonl"))
    generate.add_argument("--kind", choices=("benchmark", "pilot"), default="benchmark")
    generate.add_argument("--config", type=Path, default=Path("configs/generation.yaml"))
    generate.add_argument("--results-dir", type=Path, default=Path("results"))
    generate.add_argument("--run-id", default=None)
    mode = generate.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="explicit read-only planning (the default)")
    mode.add_argument("--allow-paid", action="store_true", help="execute only with separate owner spending authorization")
    costs = commands.add_parser("costs", help="offline project accounting from the saved journal")
    costs.add_argument("--results-dir", type=Path, default=Path("results"))
    costs.add_argument("--stage", default=None)
    repair = commands.add_parser("reconcile", help="append verified billing evidence; never sends a request")
    repair.add_argument("--results-dir", type=Path, default=Path("results"))
    repair.add_argument("--attempt-id", required=True)
    repair.add_argument("--actual-cost-usd", required=True, type=decimal_value)
    repair.add_argument("--note", required=True, help="billing evidence or request-ID lookup reference")
    repair.add_argument("--confirm-no-usable-response", action="store_true",
                        help="required for an interrupted attempt without a saved terminal record")
    evaluate = commands.add_parser("evaluate", help="judge saved generations; dry-run by default")
    evaluate.add_argument("--config", type=Path, default=Path("configs/judges.yaml"))
    evaluate.add_argument("--results-dir", type=Path, default=Path("results"))
    evaluate.add_argument("--generation-run-id", required=True)
    evaluate.add_argument("--kind", choices=("benchmark", "pilot"), default="benchmark")
    evaluate.add_argument("--run-id", default=None)
    eval_mode = evaluate.add_mutually_exclusive_group()
    eval_mode.add_argument("--dry-run", action="store_true")
    eval_mode.add_argument("--allow-paid", action="store_true")
    analysis = commands.add_parser("analyze", help="offline completeness and task-level aggregation")
    analysis.add_argument("--results-dir", type=Path, default=Path("results"))
    analysis.add_argument("--run-id", required=True)
    sanity = commands.add_parser("sanity", help="twelve cases per judge; dry-run by default")
    sanity.add_argument("--dataset", type=Path, default=Path("datasets/judge_sanity.jsonl"))
    sanity.add_argument("--config", type=Path, default=Path("configs/sanity.deepinfra.yaml"))
    sanity.add_argument("--results-dir", type=Path, default=Path("results"))
    sanity.add_argument("--run-id", default=None, help="reuse to resume; a new ID schedules a fresh full suite")
    sanity_mode = sanity.add_mutually_exclusive_group()
    sanity_mode.add_argument("--dry-run", action="store_true")
    sanity_mode.add_argument("--allow-paid", action="store_true")
    sanity_report = commands.add_parser("sanity-report", help="offline expected/actual verdicts and readiness")
    sanity_report.add_argument("--results-dir", type=Path, default=Path("results"))
    sanity_report.add_argument("--run-id", required=True)
    pilot_plan = commands.add_parser("pilot-plan", help="offline combined pilot estimate; never dispatches")
    pilot_plan.add_argument("--dataset", type=Path, default=Path("datasets/pilot.jsonl"))
    pilot_plan.add_argument("--generation-config", type=Path, default=Path("configs/generation.pilot.yaml"))
    pilot_plan.add_argument("--judge-config", type=Path, default=Path("configs/judges.pilot.yaml"))
    pilot_plan.add_argument("--results-dir", type=Path, default=Path("results"))
    pilot_plan.add_argument("--generation-run-id", default=None, help="use exact saved answers to replan judging")
    pilot_report = commands.add_parser("pilot-report", help="offline pilot diagnostics and full-run projection")
    pilot_report.add_argument("--results-dir", type=Path, default=Path("results"))
    pilot_report.add_argument("--run-id", required=True, help="saved pilot evaluation run ID")
    pilot_report.add_argument("--benchmark", type=Path, default=None,
                              help="benchmark JSONL for cost projection; can be a relocated saved copy")
    benchmark_plan = commands.add_parser("benchmark-plan", help="offline frozen benchmark planning")
    benchmark_plan.add_argument("--dataset", type=Path, default=Path("datasets/benchmark.jsonl"))
    benchmark_plan.add_argument("--generation-config", type=Path, default=Path("configs/generation.benchmark.frozen.yaml"))
    benchmark_plan.add_argument("--judge-config", type=Path, default=Path("configs/judges.benchmark.frozen.yaml"))
    benchmark_plan.add_argument("--freeze", type=Path, default=Path("reports/m6_freeze.approved.json"))
    benchmark_plan.add_argument("--generation-run-id", default=None)
    benchmark_plan.add_argument("--evaluation-run-id", default="m7-benchmark-evaluation-v1")
    benchmark_plan.add_argument("--results-dir", type=Path, default=Path("results"))
    benchmark_report = commands.add_parser("benchmark-report", help="offline completeness/cost/latency evidence")
    benchmark_report.add_argument("--generation-run-id", required=True)
    benchmark_report.add_argument("--run-id", required=True)
    benchmark_report.add_argument("--results-dir", type=Path, default=Path("results"))
    statistics = commands.add_parser("benchmark-analysis", help="M8 frozen task statistics and optional offline exports")
    statistics.add_argument("--results-dir", type=Path, default=Path("results/frozen/m7-benchmark-evaluation-v1"))
    statistics.add_argument("--generation-run-id", default="m7-benchmark-generation-v1")
    statistics.add_argument("--run-id", default="m7-benchmark-evaluation-v1")
    statistics.add_argument("--output-dir", type=Path, default=None, help="write derived tables/figures outside raw artifacts")
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "generate":
            if args.allow_paid and not args.run_id:
                raise ValueError("live generation requires a stable --run-id; reuse it to resume")
            config = load_config(args.config)
            tasks = load_tasks(args.dataset, args.kind)
            schedule = build_schedule(tasks, config, args.config.parent, file_digest(args.dataset))
            manifest = make_manifest(args.run_id or uuid4().hex, config, args.dataset, args.config, schedule)
            if args.allow_paid:
                report = execute(args.results_dir, manifest, config, args.dataset, args.config, allow_paid=True)
                code = 0 if report["complete"] and report["accounting_complete"] and report["budget_within_limits"] else 1
            else:
                if args.run_id:
                    saved_path = args.results_dir / "runs" / manifest.run_id / "manifest.json"
                    if saved_path.exists() and read_manifest(saved_path).identity != manifest.identity:
                        raise ValueError("saved run differs from current dataset/configuration/schedule")
                report = plan_report(schedule, Journal(args.results_dir), config)
                code = 0
        elif args.command == "evaluate":
            if args.allow_paid and not args.run_id:
                raise ValueError("live evaluation requires a stable --run-id; reuse it to resume")
            from .evaluation import build_evaluation, evaluation_report, execute_evaluation, load_judges
            config = load_judges(args.config)
            manifest = build_evaluation(args.results_dir, args.generation_run_id, args.kind,
                                        config, args.config, args.run_id or uuid4().hex)
            if args.allow_paid:
                report = execute_evaluation(args.results_dir, manifest, config, args.config, allow_paid=True)
                code = 0 if report["complete"] and report["accounting_complete"] and report["budget_within_limits"] else 1
            else:
                path = args.results_dir / "runs" / manifest.run_id / "manifest.json"
                if path.exists() and read_manifest(path).identity != manifest.identity:
                    raise ValueError("saved evaluation differs from current inputs/configuration")
                report = evaluation_report(manifest, Journal(args.results_dir), config)
                code = 0
        elif args.command == "sanity":
            from .sanity import build_sanity, execute_sanity, load_sanity, load_sanity_config, sanity_plan
            if args.allow_paid and not args.run_id:
                raise ValueError("live sanity execution requires a stable --run-id; reuse it to resume")
            config = load_sanity_config(args.config)
            manifest = build_sanity(args.dataset, config, args.config, args.run_id or uuid4().hex)
            if args.allow_paid:
                report = execute_sanity(args.results_dir, manifest, config, args.dataset,
                                        args.config, allow_paid=True)
                code = 0 if report["ready"] else 1
            else:
                path = args.results_dir / "runs" / manifest.run_id / "manifest.json"
                if path.exists() and read_manifest(path).identity != manifest.identity:
                    raise ValueError("saved sanity run differs from current inputs/configuration")
                report = sanity_plan(manifest, Journal(args.results_dir), config)
                report["critical_cases_per_judge"] = sum(c.critical for c in load_sanity(args.dataset))
                code = 0
        elif args.command == "sanity-report":
            from .sanity import sanity_report
            report = sanity_report(args.results_dir, args.run_id)
            code = 0 if report["ready"] else 1
        elif args.command == "pilot-plan":
            from .pilot import pilot_plan
            report = pilot_plan(args.results_dir, args.dataset, args.generation_config,
                                args.judge_config, args.generation_run_id)
            code = 0
        elif args.command == "pilot-report":
            from .pilot import pilot_report
            report = pilot_report(args.results_dir, args.run_id, args.benchmark)
            code = 0 if report["ready_for_owner_review"] else 1
        elif args.command == "analyze":
            from .analysis import analyze
            report = analyze(args.results_dir, args.run_id)
            code = 0
        elif args.command == "benchmark-plan":
            from .benchmark import benchmark_plan
            report = benchmark_plan(args.results_dir, args.dataset, args.generation_config,
                                    args.judge_config, args.freeze, args.generation_run_id,
                                    args.evaluation_run_id)
            code = 0
        elif args.command == "benchmark-report":
            from .benchmark import benchmark_report
            report = benchmark_report(args.results_dir, args.generation_run_id, args.run_id)
            code = 0 if report["ready_for_owner_review"] else 1
        elif args.command == "benchmark-analysis":
            from .benchmark_analysis import benchmark_analysis
            if args.output_dir is not None:
                from .analysis_exports import safe_output_directory
                safe_output_directory(args.results_dir, args.output_dir)
            report = benchmark_analysis(args.results_dir, args.generation_run_id, args.run_id)
            if args.output_dir is not None:
                from .analysis_exports import export_analysis
                export_analysis(report, args.results_dir, args.output_dir)
            code = 0
        elif args.command == "costs":
            prior = project_prior(args.results_dir) if args.stage is None else decimal_value("0")
            report = stringify_costs(Journal(args.results_dir).costs(prior, stage=args.stage))
            code = 0
        else:
            report = reconcile(args.results_dir, args.attempt_id, args.actual_cost_usd, args.note,
                               args.confirm_no_usable_response)
            code = 0
        print(json.dumps(report, indent=2))
        return code
    except ValidationError as exc:
        print(json.dumps({"error": "schema validation failed", "details": exc.errors(
            include_input=False, include_url=False, include_context=False)}, indent=2), file=sys.stderr)
    except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
