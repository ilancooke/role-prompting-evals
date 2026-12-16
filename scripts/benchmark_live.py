"""M7 recorded SDK/DeepEval runner; tool-dispatched curl owns HTTP delivery.

No command in this script makes network requests or changes account settings.
"""

import argparse
from decimal import Decimal
import json
import os
from pathlib import Path

import httpx
from openai import OpenAI
from pydantic import TypeAdapter

from role_prompting_evals.benchmark import (approved_execution, benchmark_report,
                                          judging_projection, validate_attempt)
from role_prompting_evals.data import canonical, file_digest, load_config, load_tasks, strict_json
from role_prompting_evals.evaluation import build_evaluation, execute_evaluation, load_judges
from role_prompting_evals.generation import execute, make_manifest, save_inputs
from role_prompting_evals.planning import build_schedule
from role_prompting_evals.schemas import Identifier
from role_prompting_evals.storage import Journal, project_lock, project_prior, read_manifest, write_new
from pilot_live import complete_dispatch, immutable_copy
from pilot_transport import CurlToolTransport


def capture_context(args, manifest):
    target = args.results_dir / "runs" / manifest.run_id / "environment"
    for name, path in (("m6-freeze.json", args.freeze), ("authorization.json", args.authorization)):
        immutable_copy(target / name, path.read_bytes())
    approval = strict_json(args.authorization.read_text())
    metadata = Path(approval["metadata_snapshot"])
    if file_digest(metadata) != approval["metadata_sha256"]:
        raise ValueError("M7 supplemental provider preflight differs from authorization")
    immutable_copy(target / "public-preflight.json", metadata.read_bytes())
    for name in ("benchmark_live.py", "pilot_transport.py"):
        immutable_copy(target / name, Path(__file__).with_name(name).read_bytes())
    package = Path(__file__).resolve().parents[1] / "src/role_prompting_evals"
    for path in sorted(package.glob("*.py")):
        immutable_copy(target / "source" / path.name, path.read_bytes())


def pending_dispatch(root, queue, run_id):
    TypeAdapter(Identifier).validate_python(run_id)
    pending = queue / "pending.json"
    if not pending.exists():
        return {"pending": False}
    metadata = strict_json(pending.read_text())
    directory = Path(metadata["directory"])
    if directory.parent != queue or directory.name != f"request-{metadata['sequence']:03d}":
        raise ValueError("unexpected benchmark request directory")
    journal = Journal(root)
    inflight = [s for s in journal.started.values()
                if s.attempt_id not in journal.results and s.attempt_id not in journal.reconciled]
    if len(inflight) != 1 or inflight[0].run_id != run_id or inflight[0].stage != "m7-benchmark":
        raise ValueError("expected exactly one durable in-flight M7 benchmark attempt")
    start = inflight[0]
    manifest = journal.manifests[run_id]
    approval_path = root / "runs" / run_id / "environment/authorization.json"
    approval = strict_json(approval_path.read_text())
    budget = manifest.config["budget"]
    if (approval.get("execution_authorized") is not True
            or Decimal(budget["stage_limit_usd"]) != Decimal(approval["stage_limit_usd"])):
        raise ValueError("benchmark dispatch lacks matching paid authorization")
    item = next(r for r in manifest.schedule if r.request_key == start.request_key)
    expected = {key: value for key, value in item.body.items() if key != "extra_body"}
    expected.update(item.body["extra_body"])
    if canonical(strict_json((directory / "request.json").read_text())) != canonical(expected):
        raise ValueError("paused SDK request differs from immutable benchmark manifest")
    project = journal.costs(project_prior(root))
    stage = journal.costs(stage=start.stage)
    if (set(project["unknown_cost_attempts"]) != {start.attempt_id}
            or project["accounted_usd"] + Decimal(budget["headroom_usd"]) >= Decimal(budget["project_limit_usd"])
            or stage["accounted_usd"] >= Decimal(budget["stage_limit_usd"])):
        raise ValueError("benchmark dispatch fails cumulative reservation/budget gate")
    record = {"pending": True, "sequence": metadata["sequence"], "attempt_id": start.attempt_id,
              "request_key": start.request_key, "request_sha256": file_digest(directory / "request.json"),
              "run_id": run_id, "model": item.model_key, "task": item.task_id,
              "directory": str(directory)}
    fd = os.open(directory / "dispatched.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(canonical(record) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return record


def run(args):
    if not args.allow_paid:
        raise ValueError("benchmark requires --allow-paid and explicit owner spending approval")
    for run_id in (args.run_id, args.generation_run_id):
        TypeAdapter(Identifier).validate_python(run_id)
    generation, judges = load_config(args.generation_config), load_judges(args.judge_config)
    approved_execution(args.results_dir, generation, judges, args.dataset,
                       args.generation_config, args.judge_config, args.freeze, args.authorization)
    if args.phase == "generate":
        if args.run_id != args.generation_run_id:
            raise ValueError("generation run ID must match the declared benchmark source")
        config, config_path = generation, args.generation_config
        schedule = build_schedule(load_tasks(args.dataset, "benchmark"), generation,
                                  config_path.parent, file_digest(args.dataset))
        manifest = make_manifest(args.run_id, generation, args.dataset, config_path, schedule)
        input_dataset = args.dataset
    else:
        config, config_path = judges, args.judge_config
        source = read_manifest(args.results_dir / "runs" / args.generation_run_id / "manifest.json")
        expected = build_schedule(load_tasks(args.dataset, "benchmark"), generation,
                                  args.generation_config.parent, file_digest(args.dataset))
        if (source.config != generation.model_dump(mode="json")
                or source.dataset_sha256 != file_digest(args.dataset) or source.schedule != expected):
            raise ValueError("judging source differs from the approved generation profile")
        manifest = build_evaluation(args.results_dir, args.generation_run_id, "benchmark", judges,
                                    config_path, args.run_id)
        forecast = judging_projection(args.results_dir, manifest,
                                      strict_json(args.freeze.read_text())["pilot_evaluation_run_id"])
        if not forecast["fits_authorized_remaining_allowance"]:
            raise ValueError("complete remaining judging cohort forecast cannot fit approved allowance; pause for owner review")
        input_dataset = args.results_dir / "runs" / args.generation_run_id / "inputs/dataset.jsonl"
    if manifest.environment != strict_json(args.freeze.read_text())["environment"]:
        raise ValueError("benchmark runtime/dependency versions differ from freeze")
    journal = Journal(args.results_dir)
    for item in manifest.schedule:
        existing = journal.success(item.request_key)
        if existing is not None:
            validate_attempt(item, existing)
    # Preserve context even when no client is constructed on a complete resume.
    with project_lock(args.results_dir):
        if args.phase == "evaluate":
            immutable_copy(args.results_dir / "runs" / args.run_id / "inputs/judge_prompt.txt",
                           (config_path.parent / config.prompt_path).read_bytes())
        save_inputs(args.results_dir, manifest, input_dataset, config_path, config)
        capture_context(args, manifest)
    secret = os.environ.get("OPENROUTER_API_KEY", "")
    if args.env_file is not None and not secret:
        from dotenv import dotenv_values
        secret = dotenv_values(args.env_file, interpolate=False).get("OPENROUTER_API_KEY", "")
    if not secret or not secret.strip():
        raise ValueError("OPENROUTER_API_KEY is required for authorized execution/resume")
    os.environ["OPENROUTER_API_KEY"] = secret

    def factory(config, key):
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      timeout=config.timeout_seconds,
                      http_client=httpx.Client(transport=CurlToolTransport(args.queue)))

    if args.phase == "generate":
        return execute(args.results_dir, manifest, config, args.dataset, config_path,
                       allow_paid=True, client_factory=factory, result_validator=validate_attempt)
    return execute_evaluation(args.results_dir, manifest, config, config_path,
                              allow_paid=True, client_factory=factory, result_validator=validate_attempt)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    live = commands.add_parser("run")
    live.add_argument("--phase", choices=("generate", "evaluate"), required=True)
    live.add_argument("--run-id", required=True)
    live.add_argument("--generation-run-id", default="m7-benchmark-generation-v1")
    live.add_argument("--allow-paid", action="store_true")
    live.add_argument("--env-file", type=Path, default=None)
    live.add_argument("--dataset", type=Path, default=Path("datasets/benchmark.jsonl"))
    live.add_argument("--generation-config", type=Path, default=Path("configs/generation.benchmark.approved.yaml"))
    live.add_argument("--judge-config", type=Path, default=Path("configs/judges.benchmark.approved.yaml"))
    live.add_argument("--freeze", type=Path, default=Path("reports/m6_freeze.approved.json"))
    live.add_argument("--authorization", type=Path, default=Path("reports/m7_authorization.approved.json"))
    pending = commands.add_parser("pending")
    pending.add_argument("--run-id", required=True)
    complete = commands.add_parser("complete")
    complete.add_argument("--sequence", type=int, required=True)
    complete.add_argument("--curl-exit", type=int, required=True)
    for command in (live, pending, complete):
        command.add_argument("--queue", type=Path, default=Path(".cache/m7-live/queue"))
        command.add_argument("--results-dir", type=Path, default=Path("results"))
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            report = run(args)
        elif args.command == "pending":
            report = pending_dispatch(args.results_dir, args.queue, args.run_id)
        else:
            report = complete_dispatch(args.queue, args.sequence, args.curl_exit)
        print(json.dumps(report, indent=2))
        return 0 if args.command != "run" or (report["complete"] and report["accounting_complete"] and report["budget_within_limits"]) else 1
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
