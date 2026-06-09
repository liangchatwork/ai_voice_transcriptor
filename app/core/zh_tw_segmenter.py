import re
from dataclasses import dataclass
from typing import Dict, List, Optional


STRONG_PUNCTUATION = "。！？!?"
WEAK_PUNCTUATION = "，、；：,;:"
CLOSING_QUOTES = "」』）)]\"'"

DEFAULT_MAX_DISPLAY_WIDTH = 28
DEFAULT_MIN_DISPLAY_WIDTH = 6
DEFAULT_MAX_DURATION = 6.0
DEFAULT_MIN_DURATION = 1.0

# Taiwan Mandarin / casual speech soft boundaries.
SOFT_BOUNDARY_WORDS = [
    "然後",
    "所以",
    "但是",
    "可是",
    "不過",
    "其實",
    "就是",
    "如果",
    "因為",
    "而且",
    "另外",
    "接著",
    "總之",
    "簡單講",
    "老實說",
    "基本上",
    "對",
    "好",
    "啦",
    "喔",
    "欸",
    "耶",
    "嘛",
    "齁",
]


@dataclass
class SubtitleChunk:
    text: str
    start: float
    end: float


def normalize_text(text: str) -> str:
    """
    Basic cleanup for subtitle text.

    This does not convert Simplified Chinese to Traditional Chinese yet.
    That should be handled by a future text normalizer if needed.
    """
    text = str(text).strip()

    # Normalize whitespace.
    text = re.sub(r"\s+", " ", text)

    # Remove extra spaces around Chinese punctuation.
    text = re.sub(r"\s*([，。！？、；：])\s*", r"\1", text)

    # Normalize repeated punctuation.
    text = re.sub(r"。{2,}", "。", text)
    text = re.sub(r"，{2,}", "，", text)
    text = re.sub(r"！{2,}", "！", text)
    text = re.sub(r"？{2,}", "？", text)

    return text.strip()


def display_width(text: str) -> int:
    """
    Estimate display width for mixed Chinese / English text.

    Rules:
        - CJK characters count as 2
        - ASCII letters/digits count as 1
        - Spaces count as 1
        - Punctuation mostly counts as 1 or 2 depending on type

    This is not perfect, but works better than len() for subtitles.
    """
    width = 0

    for char in text:
        code = ord(char)

        # CJK Unified Ideographs
        if 0x4E00 <= code <= 0x9FFF:
            width += 2
        # CJK punctuation and full-width forms
        elif 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF:
            width += 2
        else:
            width += 1

    return width


def is_strong_boundary(char: str) -> bool:
    return char in STRONG_PUNCTUATION


def is_weak_boundary(char: str) -> bool:
    return char in WEAK_PUNCTUATION


def is_boundary_char(char: str) -> bool:
    return is_strong_boundary(char) or is_weak_boundary(char)


def consume_closing_quotes(text: str, index: int) -> int:
    """
    If punctuation is followed by closing quotes/brackets, include them.
    """
    while index + 1 < len(text) and text[index + 1] in CLOSING_QUOTES:
        index += 1

    return index


def find_best_split_index(
    text: str,
    max_display_width: int = DEFAULT_MAX_DISPLAY_WIDTH,
    min_display_width: int = DEFAULT_MIN_DISPLAY_WIDTH,
) -> Optional[int]:
    """
    Find a natural split position for a long subtitle text.

    Priority:
        1. Strong punctuation before max width.
        2. Weak punctuation before max width.
        3. Soft Taiwan Mandarin boundary words.
        4. Space between English words.
        5. Hard split near max width.
    """
    if display_width(text) <= max_display_width:
        return None

    best_strong = None
    best_weak = None
    best_soft = None
    best_space = None

    current_width = 0

    for i, char in enumerate(text):
        char_width = display_width(char)
        current_width += char_width

        if current_width < min_display_width:
            continue

        if current_width > max_display_width:
            break

        if is_strong_boundary(char):
            best_strong = consume_closing_quotes(text, i) + 1
        elif is_weak_boundary(char):
            best_weak = consume_closing_quotes(text, i) + 1
        elif char == " ":
            best_space = i + 1

        for word in SOFT_BOUNDARY_WORDS:
            if text.startswith(word, i):
                # Prefer splitting before connective words, but avoid empty chunk.
                if display_width(text[:i]) >= min_display_width:
                    best_soft = i

    if best_strong is not None:
        return best_strong

    if best_weak is not None:
        return best_weak

    if best_soft is not None:
        return best_soft

    if best_space is not None:
        return best_space

    return hard_split_index(text, max_display_width=max_display_width)


def hard_split_index(text: str, max_display_width: int) -> int:
    """
    Hard split text near max display width.
    """
    current_width = 0

    for i, char in enumerate(text):
        current_width += display_width(char)

        if current_width >= max_display_width:
            return i + 1

    return len(text)


def split_text_recursively(
    text: str,
    max_display_width: int = DEFAULT_MAX_DISPLAY_WIDTH,
    min_display_width: int = DEFAULT_MIN_DISPLAY_WIDTH,
) -> List[str]:
    """
    Split text into subtitle-friendly chunks recursively.
    """
    text = normalize_text(text)

    if not text:
        return []

    chunks = []
    remaining = text

    while remaining:
        remaining = remaining.strip()

        if display_width(remaining) <= max_display_width:
            chunks.append(remaining)
            break

        split_index = find_best_split_index(
            remaining,
            max_display_width=max_display_width,
            min_display_width=min_display_width,
        )

        if split_index is None or split_index <= 0:
            split_index = hard_split_index(
                remaining,
                max_display_width=max_display_width,
            )

        left = remaining[:split_index].strip()
        right = remaining[split_index:].strip()

        if left:
            chunks.append(left)

        remaining = right

        if not remaining:
            break

    return merge_too_short_chunks(
        chunks,
        min_display_width=min_display_width,
        max_display_width=max_display_width,
    )


def merge_too_short_chunks(
    chunks: List[str],
    min_display_width: int = DEFAULT_MIN_DISPLAY_WIDTH,
    max_display_width: int = DEFAULT_MAX_DISPLAY_WIDTH,
) -> List[str]:
    """
    Avoid overly short subtitles by merging short chunks with neighbors.
    """
    if not chunks:
        return []

    merged: List[str] = []

    for chunk in chunks:
        chunk = chunk.strip()

        if not chunk:
            continue

        if not merged:
            merged.append(chunk)
            continue

        current_width = display_width(chunk)
        previous_width = display_width(merged[-1])

        can_merge = previous_width + current_width <= max_display_width

        if current_width < min_display_width and can_merge:
            merged[-1] = join_subtitle_text(merged[-1], chunk)
        else:
            merged.append(chunk)

    # One more pass: if first chunk is too short, merge forward.
    if len(merged) >= 2 and display_width(merged[0]) < min_display_width:
        if display_width(merged[0]) + display_width(merged[1]) <= max_display_width:
            merged[1] = join_subtitle_text(merged[0], merged[1])
            merged = merged[1:]

    return merged


def join_subtitle_text(left: str, right: str) -> str:
    """
    Join two subtitle chunks without adding unnecessary spaces for Chinese.
    """
    left = left.strip()
    right = right.strip()

    if not left:
        return right

    if not right:
        return left

    if is_ascii_tail(left) and is_ascii_head(right):
        return left + " " + right

    return left + right


def is_ascii_tail(text: str) -> bool:
    return bool(text and text[-1].isascii() and text[-1].isalnum())


def is_ascii_head(text: str) -> bool:
    return bool(text and text[0].isascii() and text[0].isalnum())


def estimate_chunk_timings(
    start: float,
    end: float,
    chunks: List[str],
    min_duration: float = DEFAULT_MIN_DURATION,
    max_duration: float = DEFAULT_MAX_DURATION,
) -> List[SubtitleChunk]:
    """
    Estimate timings for text chunks when word timestamps are unavailable.

    We distribute time by display width, then clamp obvious extremes.
    """
    if not chunks:
        return []

    duration = max(float(end) - float(start), 0.1)

    if len(chunks) == 1:
        return [
            SubtitleChunk(
                text=chunks[0],
                start=float(start),
                end=float(end),
            )
        ]

    weights = [max(display_width(chunk), 1) for chunk in chunks]
    total_weight = sum(weights)

    result: List[SubtitleChunk] = []
    current_start = float(start)

    for index, chunk in enumerate(chunks):
        if index == len(chunks) - 1:
            current_end = float(end)
        else:
            ratio = weights[index] / total_weight
            estimated_duration = duration * ratio

            # This clamp is intentionally soft. If total duration is very short,
            # we should not force impossible timings.
            if duration >= len(chunks) * min_duration:
                estimated_duration = max(estimated_duration, min_duration)

            estimated_duration = min(estimated_duration, max_duration)

            current_end = min(float(end), current_start + estimated_duration)

        result.append(
            SubtitleChunk(
                text=chunk,
                start=current_start,
                end=current_end,
            )
        )

        current_start = current_end

    # Ensure strictly increasing and exact final end.
    fixed = fix_timing_boundaries(result, original_end=float(end))

    return fixed


def fix_timing_boundaries(
    chunks: List[SubtitleChunk],
    original_end: float,
) -> List[SubtitleChunk]:
    """
    Ensure subtitle timings are monotonic and final segment ends at original_end.
    """
    if not chunks:
        return []

    fixed: List[SubtitleChunk] = []

    for chunk in chunks:
        start = chunk.start
        end = chunk.end

        if fixed and start < fixed[-1].end:
            start = fixed[-1].end

        if end <= start:
            end = start + 0.1

        fixed.append(
            SubtitleChunk(
                text=chunk.text,
                start=start,
                end=end,
            )
        )

    fixed[-1].end = max(fixed[-1].start + 0.1, original_end)

    return fixed


def segment_text(
    text: str,
    max_chars: Optional[int] = None,
    max_display_width: int = DEFAULT_MAX_DISPLAY_WIDTH,
    min_display_width: int = DEFAULT_MIN_DISPLAY_WIDTH,
) -> List[str]:
    """
    Segment plain text into subtitle-friendly text chunks.

    max_chars is kept for backward compatibility.
    New logic uses display width instead of raw character count.
    """
    if max_chars is not None:
        # Approximate old max_chars to display width.
        max_display_width = max(max_display_width, max_chars * 2)

    return split_text_recursively(
        text,
        max_display_width=max_display_width,
        min_display_width=min_display_width,
    )


def segment_asr_segments(
    raw_segments: List[Dict],
    max_chars: Optional[int] = None,
    max_display_width: int = DEFAULT_MAX_DISPLAY_WIDTH,
    min_display_width: int = DEFAULT_MIN_DISPLAY_WIDTH,
    min_duration: float = DEFAULT_MIN_DURATION,
    max_duration: float = DEFAULT_MAX_DURATION,
) -> List[Dict]:
    """
    Convert raw ASR segments into subtitle-friendly segments.

    Input:
        [
            {"start": 0.0, "end": 8.0, "text": "..."}
        ]

    Output:
        [
            {"start": 0.0, "end": 3.2, "text": "..."},
            {"start": 3.2, "end": 8.0, "text": "..."}
        ]

    Since word timestamps are not available in the current backend, timing is
    estimated by text display width.
    """
    output_segments: List[Dict] = []

    for segment in raw_segments:
        start = float(segment.get("start", 0.0))
        end = float(segment.get("end", start + 0.1))
        text = normalize_text(str(segment.get("text", "")))

        if not text:
            continue

        text_chunks = segment_text(
            text,
            max_chars=max_chars,
            max_display_width=max_display_width,
            min_display_width=min_display_width,
        )

        timed_chunks = estimate_chunk_timings(
            start=start,
            end=end,
            chunks=text_chunks,
            min_duration=min_duration,
            max_duration=max_duration,
        )

        for chunk in timed_chunks:
            output_segments.append(
                {
                    "start": chunk.start,
                    "end": chunk.end,
                    "text": chunk.text,
                }
            )

    return smooth_subtitle_segments(output_segments)


def smooth_subtitle_segments(
    segments: List[Dict],
    min_gap: float = 0.02,
) -> List[Dict]:
    """
    Clean final subtitle timing boundaries.

    This prevents tiny overlaps after splitting.
    """
    if not segments:
        return []

    sorted_segments = sorted(segments, key=lambda item: (item["start"], item["end"]))
    smoothed: List[Dict] = []

    for segment in sorted_segments:
        current = {
            "start": float(segment["start"]),
            "end": float(segment["end"]),
            "text": str(segment["text"]).strip(),
        }

        if not current["text"]:
            continue

        if smoothed:
            previous = smoothed[-1]

            if current["start"] < previous["end"] + min_gap:
                current["start"] = previous["end"]

            if current["end"] <= current["start"]:
                current["end"] = current["start"] + 0.1

        smoothed.append(current)

    return smoothed