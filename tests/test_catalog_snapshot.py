import io
import json

import pytest

from scripts import snapshot_catalog


def test_snapshot_uses_only_public_metadata_urls_and_records_hashes(tmp_path, monkeypatch):
    urls = []
    def open_public(url, timeout):
        urls.append(url)
        assert timeout == 30
        if url.endswith("/endpoints"):
            data = {"data": {"id": "offline/model", "endpoints": []}}
        else:
            data = {"data": [{"id": "offline/model", "pricing": {"prompt": "0.1"}}, {"id": "other/model"}]}
        return io.BytesIO(json.dumps(data).encode())
    monkeypatch.setattr(snapshot_catalog, "urlopen", open_public)
    directory = tmp_path / "snapshot"
    manifest = snapshot_catalog.snapshot(directory, ["offline/model"])
    assert urls == ["https://openrouter.ai/api/v1/models", "https://openrouter.ai/api/v1/models/offline/model/endpoints"]
    assert manifest["inference_calls"] == 0
    assert len(json.loads((directory / "models.json").read_text())["data"]) == 1
    from role_prompting_evals.data import file_digest
    for name, metadata in manifest["files"].items():
        assert file_digest(directory / name) == metadata["sha256"]
    with pytest.raises(ValueError, match="already exists"):
        snapshot_catalog.snapshot(directory, ["offline/model"])


@pytest.mark.parametrize("models", [[], ["../invalid"], ["a/b", "a/b"]])
def test_invalid_model_ids_never_make_requests(tmp_path, models):
    with pytest.raises(ValueError, match="unique explicit"):
        snapshot_catalog.snapshot(tmp_path / "new", models)
