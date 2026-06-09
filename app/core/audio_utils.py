from pathlib import Path
import shutil
import subprocess
from typing import Optional


SUPPORTED_AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".m4a",
    ".flac",
    ".aac",
    ".ogg",
}

SUPPORTED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".webm",
}

SUPPORTED_MEDIA_EXTENSIONS = SUPPORTED_AUDIO_EXTENSIONS | SUPPORTED_VIDEO_EXTENSIONS


def is_supported_media_file(file_path: str) -> bool:
    """
    Check whether the input file extension is supported.
    """
    suffix = Path(file_path).suffix.lower()
    return suffix in SUPPORTED_MEDIA_EXTENSIONS


def get_supported_extensions_text() -> str:
    """
    Return supported extensions as a readable string.
    """
    return ", ".join(sorted(SUPPORTED_MEDIA_EXTENSIONS))


def check_ffmpeg_available() -> bool:
    """
    Check whether ffmpeg is available in PATH.
    """
    return shutil.which("ffmpeg") is not None


def check_ffprobe_available() -> bool:
    """
    Check whether ffprobe is available in PATH.
    """
    return shutil.which("ffprobe") is not None


def get_media_duration(file_path: str) -> Optional[float]:
    """
    Get media duration in seconds using ffprobe.

    Return:
        float seconds if successful
        None if failed
    """
    if not check_ffprobe_available():
        return None

    path = Path(file_path)

    if not path.exists():
        return None

    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]

    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )

        duration_text = result.stdout.strip()

        if not duration_text:
            return None

        return float(duration_text)

    except Exception:
        return None


def validate_input_file(file_path: str) -> None:
    """
    Validate input file before transcription.

    Raises:
        FileNotFoundError
        ValueError
        EnvironmentError
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Input file does not exist: {file_path}")

    if not path.is_file():
        raise ValueError(f"Input path is not a file: {file_path}")

    if not is_supported_media_file(file_path):
        raise ValueError(
            "Unsupported file format. "
            f"Supported formats: {get_supported_extensions_text()}"
        )

    if not check_ffmpeg_available():
        raise EnvironmentError(
            "ffmpeg is not available. Please install ffmpeg and make sure it is in PATH."
        )

    if not check_ffprobe_available():
        raise EnvironmentError(
            "ffprobe is not available. Please install ffmpeg and make sure ffprobe is in PATH."
        )