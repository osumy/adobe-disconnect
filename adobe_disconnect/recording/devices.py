"""Allocate a private X display and an audio sink for one recording on Linux."""

import os
import subprocess
import uuid
from contextlib import contextmanager


def terminate(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@contextmanager
def virtual_desktop(resolution):
    import select

    with subprocess.Popen(
        ["Xvfb", "-displayfd", "1", "-screen", "0", f"{resolution}x24", "-nolisten", "tcp"],
        stdout=subprocess.PIPE,
        text=True,
    ) as xvfb:
        try:
            ready, _, _ = select.select([xvfb.stdout], [], [], 10)
            display = xvfb.stdout.readline().strip() if ready else ""
            if not display.isdecimal():
                raise RuntimeError("Xvfb did not provide a display")
            if subprocess.run(["pactl", "info"], capture_output=True, timeout=10).returncode:
                subprocess.run(["pulseaudio", "--start"], check=True, timeout=15)
            sink = f"recording_{uuid.uuid4().hex}"
            module = subprocess.check_output(
                ["pactl", "load-module", "module-null-sink", "sink_name=" + sink],
                text=True,
                timeout=15,
            ).strip()
            try:
                yield {**os.environ, "DISPLAY": ":" + display, "PULSE_SINK": sink}
            finally:
                subprocess.run(["pactl", "unload-module", module], timeout=10)
        finally:
            terminate(xvfb)
