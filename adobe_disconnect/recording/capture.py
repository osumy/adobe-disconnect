import subprocess
from pathlib import Path
from threading import Event

from .browser import login, open_browser, play
from .devices import terminate, virtual_desktop


def capture_command(env, output_file, duration, resolution, framerate, crf, audio_bitrate):
    return [
        "nice",
        "-n",
        "10",
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-video_size",
        resolution,
        "-framerate",
        str(framerate),
        "-f",
        "x11grab",
        "-draw_mouse",
        "0",
        "-i",
        env["DISPLAY"] + ".0",
        "-f",
        "pulse",
        "-ac",
        "2",
        "-i",
        env["PULSE_SINK"] + ".monitor",
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        str(crf),
        "-c:a",
        "aac",
        "-b:a",
        audio_bitrate,
        str(output_file),
    ]


def record_episode(
    source_url: str,
    output_file: str,
    domain: str,
    username: str,
    password: str,
    resolution: str = "1280x720",
    framerate: int = 5,
    crf: int = 30,
    audio_bitrate: str = "128k",
    stop: Event | None = None,
) -> bool:
    stop = stop or Event()
    with virtual_desktop(resolution) as env, open_browser(resolution, env) as driver:
        login(driver, domain, username, password)
        duration = play(driver, source_url, stop)
        if stop.is_set():
            return False
        command = capture_command(
            env, output_file, duration, resolution, framerate, crf, audio_bitrate
        )
        with subprocess.Popen(command, env=env) as process:
            try:
                while process.poll() is None:
                    if stop.wait(1):
                        return False
                if process.returncode or not Path(output_file).stat().st_size:
                    raise RuntimeError(f"FFmpeg failed with exit code {process.returncode}")
                return True
            finally:
                terminate(process)
