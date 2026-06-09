from app.core.subtitle_writer import write_srt
from app.core.zh_tw_segmenter import segment_asr_segments


def main():
    raw_segments = [
        {
            "start": 0.0,
            "end": 7.5,
            "text": "大家好，今天我們來測試這個AI字幕工具。它主要支援台灣繁體中文，也可以處理少量英文和台語詞彙。",
        },
        {
            "start": 7.5,
            "end": 13.0,
            "text": "如果一句話太長，系統會嘗試根據標點符號和字數自動分段，讓字幕比較好閱讀。",
        },
    ]

    subtitle_segments = segment_asr_segments(raw_segments, max_chars=24)

    output_path = write_srt(
        subtitle_segments,
        "outputs/demo_output.srt",
    )

    print(f"SRT generated: {output_path}")


if __name__ == "__main__":
    main()