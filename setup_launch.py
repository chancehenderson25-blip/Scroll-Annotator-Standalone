"""Source checkout launcher. No downloads without confirmation."""
import os
from pathlib import Path
import subprocess
import sys


def main():
    if sys.version_info < (3, 12):
        sys.exit("Please install Python 3.12 or newer. See README.md.")
    os.chdir(Path(__file__).resolve().parent)
    python = Path(".venv") / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    probe = "import numpy, scipy, zarr, numcodecs, fsspec, aiohttp, PIL"
    if not python.exists() or subprocess.call([python, "-c", probe], stderr=subprocess.DEVNULL):
        print("First run: Scroll-Annotator needs a local Python environment.")
        if input("Set up .venv and download packages from requirements.txt? [y/N] ").strip().lower() not in ("y", "yes"):
            sys.exit("Setup cancelled. See README.md for manual installation.")
        if not python.exists():
            subprocess.check_call([sys.executable, "-m", "venv", ".venv"])
        subprocess.check_call([python, "-m", "pip", "install", "-r", "requirements.txt"])
    args = [str(python), "-m", "scroll_annotator", *sys.argv[1:]]
    if os.name != "nt":
        os.execv(args[0], args)
    return subprocess.call(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError, EOFError) as error:
        sys.exit(f"Could not start: {error}. See README.md for manual setup.")
    except KeyboardInterrupt:
        pass
