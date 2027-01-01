"""Desktop adapter for a single, time-bounded raster decode."""

from contextlib import nullcontext
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from threading import Event, Thread
import time

from iconevolver.services.thumbnails import MAX_REPLY, PreviewError, PreviewTimeout


def _command():
    if getattr(sys, "frozen", False):
        return [sys.executable, "--thumbnail-worker"]
    # Windows venv launchers spawn a second interpreter, which breaks the one-process
    # job limit. Start the base interpreter directly with just the trusted package roots.
    return [sys._base_executable, "-I", "-S", "-B", str(Path(__file__).with_name("thumbnail_worker.py")),
            sysconfig.get_path("purelib")]


def _environment():
    # Leave provider credentials out. Preserve the frozen bootloader's private runtime paths.
    keep = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL", "LD_LIBRARY_PATH"}
    return {k: v for k, v in os.environ.items() if k.upper() in keep or k.startswith("_PYI_")}


def _exchange(child, request, deadline, over_budget, max_reply):
    """Supervise pipe I/O as well as exit, even if a native decoder hangs."""
    finished = Event()

    def supervise():
        while child.poll() is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or (over_budget and over_budget()):
                child.kill()
                return
            if finished.wait(min(0.1, remaining) if over_budget else remaining):
                return

    watchdog = Thread(target=supervise, name="thumbnail-watchdog")
    watchdog.start()
    try:
        with child.stdin:
            child.stdin.write(request)
        reply = child.stdout.read(max_reply + 1)
        if len(reply) > max_reply:
            raise PreviewError("Oversized preview.")
        status = child.wait()
    except OSError:
        if time.monotonic() >= deadline:
            raise PreviewTimeout("Preview took too long.") from None
        raise
    finally:
        finished.set()
        watchdog.join()
    if time.monotonic() >= deadline:
        raise PreviewTimeout("Preview took too long.")
    if status or (over_budget and over_budget()):
        raise PreviewError("Preview worker failed.")
    return reply


def run_preview(request: bytes, seconds: float, *, max_reply=MAX_REPLY) -> bytes:
    deadline = time.monotonic() + seconds
    limits = nullcontext()
    try:
        with subprocess.Popen(_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env=_environment(),
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
            try:
                if sys.platform == "win32":
                    from iconevolver.clients.windows.thumbnail_job import limit_worker
                    limits = limit_worker(child)
                with limits as over_budget:
                    return _exchange(child, request, deadline, over_budget, max_reply)
            finally:
                if child.poll() is None:
                    child.kill()
    except PreviewError:
        raise
    except (OSError, ValueError, subprocess.SubprocessError):
        raise PreviewError("Unable to run the preview worker.") from None
