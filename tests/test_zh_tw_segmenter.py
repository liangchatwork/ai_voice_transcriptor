from app.core.zh_tw_segmenter import (
    display_width,
    normalize_text,
    segment_asr_segments,
    segment_text,
)


def test_normalize_text():
    assert normalize_text(" 大家好  ， 今天測試 。 ") == "大家好，今天測試。"


def test_display_width():
    assert display_width("abc") == 3
    assert display_width("中文") == 4
    assert display_width("中文abc") == 7


def test_segment_text_chinese():
    text = "大家好，今天我們來測試這個AI字幕工具。它可以把聲音檔轉成SRT字幕。"
    chunks = segment_text(text, max_display_width=24)

    assert len(chunks) >= 2
    assert all(display_width(chunk) <= 30 for chunk in chunks)


def test_segment_text_mixed_language():
    text = "這個專案支援 English code switching，也可以輸出 SRT subtitles。"
    chunks = segment_text(text, max_display_width=28)

    assert len(chunks) >= 2
    assert all(chunk.strip() for chunk in chunks)


def test_segment_asr_segments():
    raw_segments = [
        {
            "start": 0.0,
            "end": 8.0,
            "text": "老實說，這個功能其實還滿重要的，因為如果音訊太長，你會不知道它跑到哪裡。",
        }
    ]

    segments = segment_asr_segments(
        raw_segments,
        max_display_width=24,
    )

    assert len(segments) >= 2
    assert segments[0]["start"] == 0.0
    assert segments[-1]["end"] == 8.0
    assert all(segment["text"].strip() for segment in segments)