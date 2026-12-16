"""Environment-only recorded pilot runner and no-replay dispatch checks.

No command in this script performs networking. Running requires separate paid
authorization; curl delivery stays with the tool operator after pending checks.
"""

import argparse
from decimal import Decimal
import json
import os
from pathlib import Path

from openai import OpenAI
import httpx
from pydantic import TypeAdapter

from role_prompting_evals.data import canonical, file_digest, load_config, load_tasks, strict_json
from role_prompting_evals.evaluation import build_evaluation, execute_evaluation, load_judges
from role_prompting_evals.generation import execute, make_manifest
from role_prompting_evals.pilot import compatible_pilot_configs
from role_prompting_evals.planning import build_schedule
from role_prompting_evals.schemas import Identifier
from role_prompting_evals.storage import Journal, write_new
from pilot_transport import CurlToolTransport


def immutable_copy(path, contents):
    if path.exists():
        if path.read_bytes() != contents:
            raise ValueError("saved pilot environment evidence differs; preserve it and use a new run ID")
    else:
        write_new(path, contents)


def capture_context(root, manifest, benchmark):
    # Validate benchmark shape before preserving it, without generating answers.
    benchmark_tasks = load_tasks(benchmark, "benchmark")
    pilot_tasks = load_tasks(root / "runs" / manifest.run_id / "inputs/dataset.jsonl", "pilot")
    if ({t.test_case_id for t in benchmark_tasks} & {t.test_case_id for t in pilot_tasks}
            or {" ".join(t.prompt.lower().split()) for t in benchmark_tasks}
            & {" ".join(t.prompt.lower().split()) for t in pilot_tasks}):
        raise ValueError("pilot and benchmark inputs must be disjoint")
    directory = root / "runs" / manifest.run_id / "environment"
    immutable_copy(directory / "benchmark.jsonl", benchmark.read_bytes())
    context = {"manifest_identity": manifest.identity, "benchmark_sha256": file_digest(benchmark)}
    immutable_copy(directory / "pilot-context.json", (canonical(context) + "\n").encode())
    for name in ("pilot_live.py", "pilot_transport.py"):
        immutable_copy(directory / name, Path(__file__).with_name(name).read_bytes())


def pending_dispatch(root, queue, run_id):
    TypeAdapter(Identifier).validate_python(run_id)
    pending = queue / "pending.json"
    if not pending.exists():
        return {"pending": False}
    metadata = strict_json(pending.read_text())
    directory = Path(metadata["directory"])
    if directory.parent != queue or directory.name != f"request-{metadata['sequence']:03d}":
        raise ValueError("unexpected pilot request directory")
    journal = Journal(root)
    inflight = [s for s in journal.started.values()
                if s.attempt_id not in journal.results and s.attempt_id not in journal.reconciled]
    if len(inflight) != 1 or inflight[0].run_id != run_id or inflight[0].stage != "m6-pilot":
        raise ValueError("expected exactly one durably recorded in-flight M6 pilot attempt")
    start = inflight[0]
    manifest = journal.manifests[run_id]
    item = next(r for r in manifest.schedule if r.request_key == start.request_key)
    expected = {k: v for k, v in item.body.items() if k != "extra_body"}
    expected.update(item.body["extra_body"])
    if canonical(strict_json((directory / "request.json").read_text())) != canonical(expected):
        raise ValueError("paused SDK request differs from the recorded manifest")
    project, stage = journal.costs(), journal.costs(stage=start.stage)
    from role_prompting_evals.storage import project_prior
    project_total = project["accounted_usd"] + project_prior(root)
    budget = manifest.config["budget"]
    if (set(project["unknown_cost_attempts"]) != {start.attempt_id}
            or project_total + Decimal(budget["headroom_usd"]) >= Decimal(budget["project_limit_usd"])
            or stage["accounted_usd"] >= Decimal(budget["stage_limit_usd"])):
        raise ValueError("pilot dispatch fails the current project/stage accounting gate")
    record = {"sequence": metadata["sequence"], "attempt_id": start.attempt_id,
              "request_key": start.request_key, "run_id": run_id, "model": item.model_key,
              "task": item.task_id, "directory": str(directory)}
    fd = os.open(directory / "dispatched.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(canonical(record) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return {"pending": True, **record}


def complete_dispatch(queue, sequence, curl_exit):
    if sequence < 1 or curl_exit < 0:
        raise ValueError("invalid dispatch completion")
    directory = queue / f"request-{sequence:03d}"
    if not (directory / "dispatched.json").exists():
        raise ValueError("request has no durable dispatch marker")
    if (directory / "ready.json").exists():
        raise ValueError("request completion already exists")
    temporary = directory / "ready.tmp"
    with temporary.open("x") as stream:
        json.dump({"curl_exit": curl_exit}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.rename(directory / "ready.json")
    return {"released_sequence": sequence}


def run(args):
    if not args.allow_paid:
        raise ValueError("pilot execution requires --allow-paid and separate owner spending approval")
    TypeAdapter(Identifier).validate_python(args.run_id)
    generation, judges = load_config(args.generation_config), load_judges(args.judge_config)
    compatible_pilot_configs(generation, judges)
    if generation.stage != "m6-pilot" or generation.budget.stage_limit_usd <= 0:
        raise ValueError("pilot requires the approved positive shared m6-pilot allowance")
    secret = os.environ.get("OPENROUTER_API_KEY", "")
    if args.env_file is not None:
        from dotenv import dotenv_values
        secret = secret or dotenv_values(args.env_file, interpolate=False).get("OPENROUTER_API_KEY", "")
    if not secret or not secret.strip():
        raise ValueError("OPENROUTER_API_KEY is required for the separately authorized live pilot")
    os.environ["OPENROUTER_API_KEY"] = secret
    if args.phase == "generate":
        config, config_path = generation, args.generation_config
        schedule = build_schedule(load_tasks(args.dataset, "pilot"), config, config_path.parent, file_digest(args.dataset))
        manifest = make_manifest(args.run_id, config, args.dataset, config_path, schedule)
    else:
        if not args.generation_run_id:
            raise ValueError("pilot judging requires --generation-run-id")
        config, config_path = judges, args.judge_config
        manifest = build_evaluation(args.results_dir, args.generation_run_id, "pilot", config, config_path, args.run_id)
        source_benchmark = args.results_dir / "runs" / args.generation_run_id / "environment/benchmark.jsonl"
        if file_digest(source_benchmark) != file_digest(args.benchmark):
            raise ValueError("benchmark projection input differs from the saved pilot source")

    def factory(config, key):
        capture_context(args.results_dir, manifest, args.benchmark)
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      timeout=config.timeout_seconds,
                      http_client=httpx.Client(transport=CurlToolTransport(args.queue)))

    if args.phase == "generate":
        report = execute(args.results_dir, manifest, config, args.dataset, config_path,
                         allow_paid=True, client_factory=factory)
    else:
        report = execute_evaluation(args.results_dir, manifest, config, config_path,
                                    allow_paid=True, client_factory=factory)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    live = sub.add_parser("run")
    live.add_argument("--phase", choices=("generate", "evaluate"), required=True)
    live.add_argument("--run-id", required=True)
    live.add_argument("--allow-paid", action="store_true")
    live.add_argument("--env-file", type=Path, default=None)
    live.add_argument("--dataset", type=Path, default=Path("datasets/pilot.jsonl"))
    live.add_argument("--benchmark", type=Path, default=Path("datasets/benchmark.jsonl"))
    live.add_argument("--generation-config", type=Path, default=Path("configs/generation.pilot.yaml"))
    live.add_argument("--judge-config", type=Path, default=Path("configs/judges.pilot.yaml"))
    live.add_argument("--generation-run-id", default=None)
    pending = sub.add_parser("pending")
    pending.add_argument("--run-id", required=True)
    complete = sub.add_parser("complete")
    complete.add_argument("--sequence", type=int, required=True)
    complete.add_argument("--curl-exit", type=int, required=True)
    for command in (live, pending, complete):
        command.add_argument("--queue", type=Path, default=Path(".cache/m6-live-tools/queue"))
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
        print(f"ERROR: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
