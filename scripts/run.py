"""Start the local stack and stop owned processes together on Ctrl+C."""
import fcntl
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
RUN = ROOT / ".runtime"
LOG = RUN / "logs"
LOG.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:8765"


def wait_ready(url, process, log):
    for _ in range(180):
        if process.poll() is not None:
            raise RuntimeError(f"Startup failed. See {log}")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(.5)
    raise RuntimeError(f"Startup timed out. See {log}")


def main():
    lock = (RUN / "launcher.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"Shortlist is already starting or running at {URL}")
        return
    for port in (8765, 8865):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise SystemExit(f"Port {port} is occupied. Check for another instance before launching.")
    subprocess.run(["bash", "scripts/db.sh"], check=True)
    children, logs = [], []
    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    try:
        for name, command, url in (
            ("planner", ["bash", "scripts/planner.sh"], "http://127.0.0.1:8865/health"),
            ("app", [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8765"], URL + "/api/status"),
        ):
            log = (LOG / (name + ".log")).open("a")
            logs.append(log)
            child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
            children.append(child)
            wait_ready(url, child, log.name)
        print(f"Shortlist is ready at {URL} — Ctrl+C stops the local stack.", flush=True)
        while all(p.poll() is None for p in children):
            time.sleep(1)
        raise RuntimeError("A service stopped. See .runtime/logs.")
    except KeyboardInterrupt:
        pass
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
        for log in logs:
            log.close()
        subprocess.run([RUN/"tools/bin/pg_ctl", "-D", RUN/"postgres", "-m", "fast", "-w", "stop"],
                       stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
