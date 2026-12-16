"""Execute saved analysis in a fresh IPython kernel without TCP or filesystem sockets.

Invoke this script in a fresh Python process. nbclient drives an in-process
ipykernel; small adapters bridge its blocking client and output streams to nbclient.
"""

import argparse
import atexit
import os
from pathlib import Path
import tempfile


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--notebook", type=Path, default=Path("notebooks/final_results.ipynb"))
    cli.add_argument("--results-dir", type=Path, default=Path("results/frozen/m7-benchmark-evaluation-v1"))
    cli.add_argument("--output-dir", type=Path, default=Path("reports/m9_artifacts"))
    cli.add_argument("--executed-notebook", type=Path, default=Path("notebooks/final_results.ipynb"))
    args = cli.parse_args()
    import nbformat
    from nbclient import NotebookClient
    from ipykernel.inprocess.manager import InProcessKernelManager
    from traitlets.config import Config
    from role_prompting_evals.analysis_exports import safe_output_directory
    safe_output_directory(args.results_dir, args.output_dir)
    safe_output_directory(args.results_dir, args.executed_notebook.parent)
    import json
    notebook = nbformat.read(args.notebook, as_version=4)
    with tempfile.TemporaryDirectory(prefix="role-m8-kernel-") as temporary:
        temporary = Path(temporary)
        for name in ("OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CONFIDENT_API_KEY"):
            os.environ.pop(name, None)
        os.environ.update(M8_RESULTS_DIR=str(args.results_dir.resolve()),
                          M8_OUTPUT_DIR=str(args.output_dir.resolve()),
                          MPLCONFIGDIR=str(temporary / "matplotlib"),
                          IPYTHONDIR=str(temporary / "ipython"),
                          JUPYTER_CONFIG_DIR=str(temporary / "jupyter"),
                          PYDEVD_DISABLE_FILE_VALIDATION="1", PYTHONDONTWRITEBYTECODE="1")

        class LocalKernelManager(InProcessKernelManager):
            def start_kernel(self, **kwargs):
                super().start_kernel(**kwargs)
                kernel = self.kernel
                original = kernel.set_parent

                def set_parent(ident, parent, channel="shell"):
                    original(ident, parent, channel)
                    if channel == "shell":
                        # In-process dispatch sets parents before redirecting sys.stdout.
                        kernel.stdout.set_parent(parent)
                        kernel.stderr.set_parent(parent)

                kernel.set_parent = set_parent

            def client(self, **kwargs):
                result = super().client(**kwargs)
                ready = result.wait_for_ready
                result.wait_for_ready = lambda timeout=None: ready()
                return result

            def shutdown_kernel(self, now=False):
                super().shutdown_kernel()

        manager = LocalKernelManager(config=Config({"HistoryManager": {"enabled": False}}))
        client = NotebookClient(notebook, km=manager, timeout=180, allow_errors=False,
                                record_timing=False, resources={"metadata": {"path": str(Path.cwd())}})
        try:
            client.execute()
        finally:
            if manager.has_kernel:
                shell = manager.kernel.shell
                atexit.unregister(shell.atexit_operations)
                shell.atexit_operations()
                manager.shutdown_kernel(now=True)
            manager.cleanup_resources()
    args.executed_notebook.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, args.executed_notebook)
    print(json.dumps({"executed_notebook": str(args.executed_notebook),
                      "code_cells": sum(c.cell_type == "code" for c in notebook.cells),
                      "transport": "in-process kernel; no socket binds", "api_access": "blocked by notebook guards"}))


if __name__ == "__main__":
    main()
