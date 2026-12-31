"""Bootstrap an isolated, reusable local installation."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
if os.name == "nt" and Path(sys.prefix).resolve() == (ROOT / ".runtime" / "env").resolve():
    ENV = ROOT / ".runtime" / "env"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args):
    subprocess.run([str(PYTHON), *args], cwd=ROOT, check=True)


def main():
    if not (3, 11) <= sys.version_info[:2] < (3, 14) or sys.maxsize <= 2**32:
        sys.exit("Use Start-TorqueVision.cmd on Windows for automatic setup, or 64-bit Python 3.11–3.13.")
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
        sys.exit("Check the error above. Retry with Start-TorqueVision.cmd --repair on Windows or python launch.py --repair.")
