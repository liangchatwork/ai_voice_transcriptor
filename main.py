import os
import sys


def ensure_safe_standard_streams():
    """
    PyInstaller windowed mode may set sys.stdout and sys.stderr to None.

    Some third-party libraries such as whisper, tqdm, torch, or ffmpeg wrappers
    may still try to write logs/progress messages to stdout/stderr.

    If stdout/stderr is None, those libraries can crash with:
        'NoneType' object has no attribute 'write'

    This function redirects missing streams to os.devnull so the packaged exe
    can run without a console window.
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")

    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    if sys.stdin is None:
        sys.stdin = open(os.devnull, "r", encoding="utf-8")


ensure_safe_standard_streams()

from app.gui.main_window import run_app


if __name__ == "__main__":
    run_app()