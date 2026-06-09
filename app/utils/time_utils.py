def seconds_to_srt_time(seconds: float) -> str:
    """
    Convert seconds to SRT timestamp format.

    Example:
        1.25 -> 00:00:01,250
        3661.5 -> 01:01:01,500
    """
    if seconds < 0:
        seconds = 0

    milliseconds = int(round(seconds * 1000))

    hours = milliseconds // 3_600_000
    milliseconds %= 3_600_000

    minutes = milliseconds // 60_000
    milliseconds %= 60_000

    secs = milliseconds // 1000
    millis = milliseconds % 1000

    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"