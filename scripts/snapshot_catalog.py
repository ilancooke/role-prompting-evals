"""Save public OpenRouter model/endpoint metadata; never performs inference."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen


DEFAULT_MODELS = (
    "openai/gpt-6-luna", "anthropic/claude-haiku-5.5",
    "google/gemini-4-neon", "qwen/qwen4-35b-a3b",
)


def snapshot(output, models=DEFAULT_MODELS):
    if output.exists():
        raise ValueError("snapshot output already exists; use a new directory to preserve history")
    if not models or len(set(models)) != len(models) or any(
        not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.:-]+", model)
        or any(part in {".", ".."} for part in model.split("/")) for model in models
    ):
        raise ValueError("provide unique explicit author/model IDs")
    files, entries = {}, {}
    catalog_url = "https://openrouter.ai/api/v1/models"
    with urlopen(catalog_url, timeout=30) as response:
        raw_catalog = response.read()
    catalog = json.loads(raw_catalog)
    selected = [m for m in catalog["data"] if m["id"] in models]
    if {m["id"] for m in selected} != set(models):
        raise ValueError("one or more requested model IDs are absent from the public catalog")
    files["models.json"] = (json.dumps({"data": selected}, indent=2, ensure_ascii=False) + "\n").encode()
    entries["models.json"] = {
        "url": catalog_url, "source_sha256": sha256(raw_catalog).hexdigest(),
        "transformation": "Retain only requested model records; preserve each record unchanged.",
    }
    for model in models:
        url = f"{catalog_url}/{model}/endpoints"
        with urlopen(url, timeout=30) as response:
            raw = response.read()
        if json.loads(raw)["data"]["id"] != model:
            raise ValueError("endpoint response does not match the requested model")
        name = model.replace("/", "--").replace(":", "-") + "-endpoints.json"
        files[name] = raw if raw.endswith(b"\n") else raw + b"\n"
        entries[name] = {"url": url}
    for name, raw in files.items():
        entries[name]["sha256"] = sha256(raw).hexdigest()
    manifest = {"retrieved_at": datetime.now(timezone.utc).isoformat(), "inference_calls": 0, "files": entries}
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    output.mkdir(parents=True)
    for name, raw in files.items():
        (output / name).write_bytes(raw)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", action="append", dest="models")
    args = parser.parse_args(argv)
    try:
        manifest = snapshot(args.output, args.models or DEFAULT_MODELS)
    except (ValueError, KeyError, OSError) as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"Saved {len(manifest['files'])} public metadata files; 0 inference calls")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
