LANGUAGE_OPTIONS = {
    "Taiwan Mandarin / Traditional Chinese (zh-TW)": {
        "language_code": "zh",
        "display_code": "zh-TW",
        "description": "Taiwan Mandarin and Traditional Chinese subtitle output. Whisper backend uses zh.",
    },
    "English (en)": {
        "language_code": "en",
        "display_code": "en",
        "description": "English transcription.",
    },
    "Auto Detect": {
        "language_code": None,
        "display_code": "auto",
        "description": "Let the ASR model detect the language automatically.",
    },
}


def get_language_names():
    return list(LANGUAGE_OPTIONS.keys())


def get_language_info(language_name: str) -> dict:
    if language_name not in LANGUAGE_OPTIONS:
        raise ValueError(f"Unknown language option: {language_name}")

    return LANGUAGE_OPTIONS[language_name]


def get_language_code(language_name: str):
    return get_language_info(language_name)["language_code"]


def get_language_display_code(language_name: str) -> str:
    return get_language_info(language_name)["display_code"]