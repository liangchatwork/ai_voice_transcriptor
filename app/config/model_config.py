MODEL_OPTIONS = {
    "Official Whisper Large v3": {
        "model_id": "large-v3",
        "backend": "openai_whisper",
        "description": (
            "Official multilingual Whisper large-v3 model. "
            "High quality baseline for Chinese and English mixed audio."
        ),
        "quality": "high",
        "implemented": True,
        "recommended_for": ["zh-TW", "en", "auto"],
    },
    "Official Whisper Turbo": {
        "model_id": "turbo",
        "backend": "openai_whisper",
        "description": (
            "Official Whisper turbo model. Faster than large-v3 but lower quality."
        ),
        "quality": "medium-high",
        "implemented": True,
        "recommended_for": ["zh-TW", "en", "auto"],
    },
    "Best Chinese Quality": {
        "model_id": "BELLE-2/Belle-whisper-large-v3-zh-punct",
        "backend": "huggingface_transformers",
        "description": (
            "Chinese-enhanced Whisper large-v3 punctuation model. "
            "Planned for future version."
        ),
        "quality": "high",
        "implemented": False,
        "recommended_for": ["zh-TW"],
        "disabled_reason": (
            "This BELLE-2 Chinese-enhanced model is planned, but it was not fully "
            "downloaded, executed, and validated during v1 development. "
            "It is temporarily unsupported in v1."
        ),
    },
    "Best Chinese Raw": {
        "model_id": "BELLE-2/Belle-whisper-large-v3-zh",
        "backend": "huggingface_transformers",
        "description": (
            "Chinese-enhanced Whisper large-v3 model. Planned for future version."
        ),
        "quality": "high",
        "implemented": False,
        "recommended_for": ["zh-TW"],
        "disabled_reason": (
            "This BELLE-2 Chinese-enhanced model is planned, but it was not fully "
            "downloaded, executed, and validated during v1 development. "
            "It is temporarily unsupported in v1."
        ),
    },
    "Backup Turbo Chinese": {
        "model_id": "BELLE-2/Belle-whisper-large-v3-turbo-zh",
        "backend": "huggingface_transformers",
        "description": (
            "Chinese-enhanced turbo model. Planned for future version."
        ),
        "quality": "medium-high",
        "implemented": False,
        "recommended_for": ["zh-TW"],
        "disabled_reason": (
            "This BELLE-2 Chinese turbo model is planned, but it was not fully "
            "downloaded, executed, and validated during v1 development. "
            "It is temporarily unsupported in v1."
        ),
    },
}


LANGUAGE_MODEL_RECOMMENDATIONS = {
    "zh-TW": {
        "recommended_model": "Official Whisper Large v3",
        "fallback_model": "Official Whisper Turbo",
        "reason": (
            "For Taiwan Mandarin / Traditional Chinese v1, Official Whisper Large v3 "
            "is recommended because it is stable and supported in the current app. "
            "BELLE-2 Chinese-enhanced models are kept as planned roadmap options, "
            "but are temporarily unsupported in v1."
        ),
    },
    "en": {
        "recommended_model": "Official Whisper Large v3",
        "fallback_model": "Official Whisper Turbo",
        "reason": (
            "For English transcription, Official Whisper Large v3 provides the best quality "
            "among supported v1 models. Turbo can be used when speed is preferred."
        ),
    },
    "auto": {
        "recommended_model": "Official Whisper Large v3",
        "fallback_model": "Official Whisper Turbo",
        "reason": (
            "For automatic language detection, Official Whisper Large v3 is recommended "
            "because it is the strongest stable multilingual baseline in v1."
        ),
    },
}


def get_model_names():
    return list(MODEL_OPTIONS.keys())


def get_model_info(model_name: str) -> dict:
    if model_name not in MODEL_OPTIONS:
        raise ValueError(f"Unknown model name: {model_name}")

    return MODEL_OPTIONS[model_name]


def get_model_id(model_name: str) -> str:
    return get_model_info(model_name)["model_id"]


def get_model_backend(model_name: str) -> str:
    return get_model_info(model_name)["backend"]


def is_model_implemented(model_name: str) -> bool:
    return bool(get_model_info(model_name).get("implemented", False))


def get_model_disabled_reason(model_name: str) -> str:
    return get_model_info(model_name).get(
        "disabled_reason",
        "This model is not supported in the current version.",
    )


def get_recommended_model_for_language(language_display_code: str) -> str:
    """
    Return the recommended model name for a language display code.

    Examples:
        zh-TW -> Official Whisper Large v3
        en    -> Official Whisper Large v3
        auto  -> Official Whisper Large v3
    """
    recommendation = LANGUAGE_MODEL_RECOMMENDATIONS.get(language_display_code)

    if not recommendation:
        return "Official Whisper Large v3"

    recommended_model = recommendation["recommended_model"]

    if recommended_model in MODEL_OPTIONS:
        return recommended_model

    return recommendation.get("fallback_model", "Official Whisper Large v3")


def get_model_recommendation_info(language_display_code: str) -> dict:
    """
    Return model recommendation metadata for UI/log display.
    """
    return LANGUAGE_MODEL_RECOMMENDATIONS.get(
        language_display_code,
        LANGUAGE_MODEL_RECOMMENDATIONS["auto"],
    )


def get_supported_models_for_language(language_display_code: str) -> list:
    """
    Return models that are marked as suitable for the selected language.

    This includes both supported and planned models.
    Planned models are still shown in the UI so users can see the roadmap,
    but start_transcription() will block unsupported models in v1.
    """
    supported = []

    for model_name, info in MODEL_OPTIONS.items():
        if language_display_code in info.get("recommended_for", []):
            supported.append(model_name)

    return supported