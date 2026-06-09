from pathlib import Path
from typing import Dict, List

from app.utils.time_utils import seconds_to_srt_time


def write_srt(segments: List[Dict], output_path: str) -> str:
    """
    Write subtitle segments to an SRT file.

    Expected segment format:
    {
        "start": 0.0,
        "end": 2.5,
        "text": "大家好，今天我們來測試。"
    }
    """
    output_file = Path(output_path)

    if output_file.suffix.lower() != ".srt":
        output_file = output_file.with_suffix(".srt")

    output_file.parent.mkdir(parents=True, exist_ok=True)

    with output_file.open("w", encoding="utf-8") as f:
        for index, segment in enumerate(segments, start=1):
            start = seconds_to_srt_time(float(segment["start"]))
            end = seconds_to_srt_time(float(segment["end"]))
            text = str(segment["text"]).strip()

            if not text:
                continue

            f.write(f"{index}\n")
            f.write(f"{start} --> {end}\n")
            f.write(f"{text}\n\n")

    return str(output_file)