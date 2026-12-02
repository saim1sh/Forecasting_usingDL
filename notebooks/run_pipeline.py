"""Execute the documented notebooks using the project's virtual environment."""
import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for variable, directory in {"MPLCONFIGDIR": ".matplotlib", "JUPYTER_RUNTIME_DIR": ".jupyter-runtime", "IPYTHONDIR": ".ipython"}.items():
    path = ROOT / "data" / "processed" / directory
    path.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault(variable, str(path))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_DETERMINISTIC_OPS", "1")

import nbformat
from jupyter_client import KernelManager
from nbclient import NotebookClient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["all", "1", "2", "3"], default="all")
    args = parser.parse_args()
    names = ["01_prepare_olist.ipynb", "02_train_compare.ipynb", "03_evaluate_export.ipynb"]
    for index, name in enumerate(names, 1):
        if args.stage not in ("all", str(index)):
            continue
        path = ROOT / "notebooks" / name
        notebook = nbformat.read(path, as_version=4)
        manager = KernelManager(kernel_name="python3")
        manager.kernel_spec.argv[0] = sys.executable
        client = NotebookClient(notebook, km=manager, timeout=1200, resources={"metadata": {"path": str(ROOT)}})
        print("Executing", name, flush=True)
        try:
            client.execute()
        finally:
            nbformat.write(notebook, path)
            if manager.has_kernel:
                manager.shutdown_kernel(now=True)
                manager.cleanup_resources()
        print("Completed", name, flush=True)
        for cell in notebook.cells:
            for output in cell.get("outputs", []):
                if output.output_type == "stream":
                    print(output.text, end="", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
