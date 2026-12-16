"""Environment-only final-panel revalidation through the existing recorded runner.

Requires separate owner approval of the complete suite. This script performs
no networking; pilot_live.py validates each paused curl dispatch as usual.
"""

import argparse
import json
import os
from pathlib import Path

import httpx
from openai import OpenAI
from pydantic import TypeAdapter

from role_prompting_evals.sanity import build_sanity, execute_sanity, load_sanity_config
from role_prompting_evals.schemas import Identifier
from pilot_live import immutable_copy
from pilot_transport import CurlToolTransport


def run(args):
    if not args.allow_paid:
        raise ValueError("complete M6 sanity revalidation requires --allow-paid and separate owner approval")
    TypeAdapter(Identifier).validate_python(args.run_id)
    config = load_sanity_config(args.config)
    if config.stage != "m6-pilot" or config.budget.stage_limit_usd <= 0:
        raise ValueError("M6 revalidation must share the approved positive m6-pilot allowance")
    secret = os.environ.get("OPENROUTER_API_KEY", "")
    if args.env_file is not None:
        from dotenv import dotenv_values
        secret = secret or dotenv_values(args.env_file, interpolate=False).get("OPENROUTER_API_KEY", "")
    if not secret or not secret.strip():
        raise ValueError("OPENROUTER_API_KEY is required for the separately authorized suite")
    os.environ["OPENROUTER_API_KEY"] = secret
    manifest = build_sanity(args.dataset, config, args.config, args.run_id)

    def factory(config, key):
        directory = args.results_dir / "runs" / manifest.run_id / "environment"
        for name in ("run_m6_sanity.py", "pilot_transport.py", "pilot_live.py"):
            immutable_copy(directory / name, Path(__file__).with_name(name).read_bytes())
        return OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0,
                      timeout=config.timeout_seconds,
                      http_client=httpx.Client(transport=CurlToolTransport(args.queue)))

    report = execute_sanity(args.results_dir, manifest, config, args.dataset, args.config,
                            allow_paid=True, client_factory=factory)
    path = args.results_dir / "runs" / manifest.run_id / "sanity-report.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--config", type=Path, default=Path("configs/sanity.m6-final.yaml"))
    parser.add_argument("--dataset", type=Path, default=Path("datasets/judge_sanity.jsonl"))
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--queue", type=Path, default=Path(".cache/m6-live-tools/queue"))
    parser.add_argument("--env-file", type=Path, default=None)
    parser.add_argument("--allow-paid", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run(args)
        print(json.dumps({"run_id": args.run_id, "complete": report["complete"], "ready": report["ready"],
                          "inference_calls": report["inference_calls"], "project_costs": report["project_costs"],
                          "judge_results": {name: {k: v for k, v in value.items() if k != "cases"}
                                            for name, value in report["judge_results"].items()}}, indent=2))
        return 0 if report["ready"] else 1
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
