from dataclasses import dataclass
from pathlib import Path
import math
import shutil
import subprocess
import time
from typing import List, Optional

from app.core.audio_utils import check_ffmpeg_available, get_media_duration


@dataclass
class AudioChunk:
    """
    Metadata for one temporary audio chunk.

    actual_start / actual_end:
        The real audio range extracted by ffmpeg.
        This may include overlap.

    keep_start / keep_end:
        The main timeline range owned by this chunk.
        After transcription, we only keep segments whose midpoint falls inside
        this range. This prevents duplicate subtitles caused by overlap.
    """

    index: int
    total: int
    actual_start: float
    actual_end: float
    keep_start: float
    keep_end: float
    path: Path

    @property
    def start(self) -> float:
        """
        Backward-compatible alias for actual_start.
        """
        return self.actual_start

    @property
    def end(self) -> float:
        """
        Backward-compatible alias for actual_end.
        """
        return self.actual_end


def create_audio_chunks(
    input_file: str,
    chunk_seconds: float = 30.0,
    overlap_seconds: float = 2.0,
    temp_root: str = "temp",
    sample_rate: int = 16000,
) -> List[AudioChunk]:
    """
    Split input audio/video file into temporary WAV chunks using ffmpeg.

    Args:
        input_file:
            Source audio/video file path.
        chunk_seconds:
            Main length of each chunk in seconds.
            Example: 30 seconds means each chunk owns a 30-second region.
        overlap_seconds:
            Extra seconds added before and after each chunk.
            This improves transcription quality near chunk boundaries.
        temp_root:
            Root folder for temporary chunk files.
        sample_rate:
            Output sample rate for ASR.

    Returns:
        List of AudioChunk objects.

    Notes:
        We convert chunks to mono 16kHz WAV because this is stable for ASR.

        Example:
            chunk_seconds = 30
            overlap_seconds = 2

            Chunk 1:
                actual: 0 -> 32
                keep:   0 -> 30

            Chunk 2:
                actual: 28 -> 62
                keep:   30 -> 60

            Chunk 3:
                actual: 58 -> 92
                keep:   60 -> 90

        After ASR, we keep only subtitles whose midpoint falls inside keep range.
        This gives context without duplicating subtitles.
    """
    if not check_ffmpeg_available():
        raise EnvironmentError(
            "ffmpeg is not available. Please install ffmpeg and make sure it is in PATH."
        )

    input_path = Path(input_file)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file does not exist: {input_file}")

    duration = get_media_duration(str(input_path))

    if duration is None or duration <= 0:
        raise ValueError(f"Cannot detect media duration: {input_file}")

    if chunk_seconds <= 0:
        raise ValueError("chunk_seconds must be greater than 0.")

    if overlap_seconds < 0:
        raise ValueError("overlap_seconds cannot be negative.")

    if overlap_seconds >= chunk_seconds / 2:
        raise ValueError("overlap_seconds should be smaller than half of chunk_seconds.")

    timestamp = int(time.time())
    safe_stem = _safe_filename_stem(input_path.stem)
    temp_dir = Path(temp_root) / f"chunks_{safe_stem}_{timestamp}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    total_chunks = max(1, math.ceil(duration / chunk_seconds))
    chunks: List[AudioChunk] = []

    try:
        for i in range(total_chunks):
            keep_start = i * chunk_seconds
            keep_end = min((i + 1) * chunk_seconds, duration)

            actual_start = keep_start
            actual_end = keep_end

            if i > 0:
                actual_start = max(0.0, keep_start - overlap_seconds)

            if i < total_chunks - 1:
                actual_end = min(duration, keep_end + overlap_seconds)

            actual_duration = max(actual_end - actual_start, 0.1)

            chunk_path = temp_dir / f"chunk_{i + 1:04d}.wav"

            command = [
                "ffmpeg",
                "-y",
                "-ss",
                f"{actual_start:.3f}",
                "-t",
                f"{actual_duration:.3f}",
                "-i",
                str(input_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                str(sample_rate),
                "-c:a",
                "pcm_s16le",
                str(chunk_path),
            ]

            try:
                subprocess.run(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    check=True,
                )
            except subprocess.CalledProcessError as exc:
                raise RuntimeError(
                    "ffmpeg failed while creating audio chunk.\n"
                    f"Command: {' '.join(command)}\n"
                    f"Error: {exc.stderr}"
                ) from exc

            chunks.append(
                AudioChunk(
                    index=i + 1,
                    total=total_chunks,
                    actual_start=actual_start,
                    actual_end=actual_end,
                    keep_start=keep_start,
                    keep_end=keep_end,
                    path=chunk_path,
                )
            )

        return chunks

    except Exception:
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise


def cleanup_audio_chunks(chunks: List[AudioChunk]) -> None:
    """
    Remove temporary chunk files and their parent temp folder.

    This function is intentionally safe:
        - It only removes the parent folder of generated chunks.
        - It ignores missing files/folders.
    """
    if not chunks:
        return

    temp_dir: Optional[Path] = chunks[0].path.parent

    if temp_dir and temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)


def _safe_filename_stem(stem: str) -> str:
    """
    Create a simple ASCII-safe filename stem for temporary folders.

    This avoids Windows encoding/path issues when the original filename contains
    Chinese characters or special symbols.
    """
    result = []

    for char in stem:
        if char.isascii() and (char.isalnum() or char in {"_", "-"}):
            result.append(char)
        else:
            result.append("_")

    safe = "".join(result).strip("_")

    return safe if safe else "media"