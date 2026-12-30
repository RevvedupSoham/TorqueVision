"""Bootstrap an isolated, reusable local installation."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args):
    subprocess.run([str(PYTHON), *args], cwd=ROOT, check=True)


def main():
    if sys.version_info[:2] not in {(3, 11), (3, 12)} or sys.maxsize <= 2**32:
        sys.exit("Use 64-bit Python 3.11 or 3.12. For Windows, run py -3.12 launch.py")
    if not PYTHON.is_file():
        print("Creating the project environment...", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    marker = ENV / "tv-installed.txt"
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    if "--repair" in sys.argv or not marker.exists() or marker.read_text() != requirements:
        print("Installing dependencies. Keep this window open.", flush=True)
        if sys.platform == "linux":
            run("-m", "pip", "install", "torch==2.8.0", "--index-url",
                "https://download.pytorch.org/whl/cpu")
        run("-m", "pip", "install", "-r", "requirements.txt")
        run("-m", "pip", "check")
        marker.write_text(requirements)
    print("Loading model. First use requires internet and a 344 MB download.", flush=True)
    if "--check" in sys.argv:
        run("-m", "unittest", "-v", "test_pipeline", "test_server")
    else:
        run("app.py", "--open")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, subprocess.CalledProcessError) as exc:
        print(exc)
        sys.exit("Check your connection and Python version. Retry with python launch.py --repair")
