from pathlib import Path
import shutil
from typing import List


def remove_directory(path: Path) -> bool:
    """
    Remove a directory if it exists.

    Returns:
        True if removed
        False if directory did not exist
    """
    if path.exists() and path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
        return True

    return False


def cleanup_temp_cache(project_root: str = ".") -> List[str]:
    """
    Clean non-model temporary cache files.

    This removes:
        - temp/
        - all __pycache__/ folders

    It does NOT remove:
        - outputs/
        - samples/
        - model cache
    """
    root = Path(project_root).resolve()
    removed_items: List[str] = []

    temp_dir = root / "temp"
    if remove_directory(temp_dir):
        removed_items.append(str(temp_dir))

    for pycache_dir in root.rglob("__pycache__"):
        if remove_directory(pycache_dir):
            removed_items.append(str(pycache_dir))

    return removed_items


def get_whisper_cache_dir() -> Path:
    """
    Return the default openai-whisper model cache directory.

    openai-whisper usually stores models at:
        ~/.cache/whisper
    """
    return Path.home() / ".cache" / "whisper"


def get_huggingface_cache_dir() -> Path:
    """
    Return the default Hugging Face cache directory.

    Hugging Face usually stores downloaded models at:
        ~/.cache/huggingface

    On Windows, this usually resolves to:
        C:/Users/<User>/.cache/huggingface
    """
    return Path.home() / ".cache" / "huggingface"


def cleanup_whisper_model_cache() -> List[str]:
    """
    Remove local openai-whisper model cache directory.

    Warning:
        After this, official Whisper models need to be downloaded again.
    """
    removed_items: List[str] = []

    whisper_cache_dir = get_whisper_cache_dir()

    if remove_directory(whisper_cache_dir):
        removed_items.append(str(whisper_cache_dir))

    return removed_items


def cleanup_huggingface_model_cache() -> List[str]:
    """
    Remove local Hugging Face model cache directory.

    Warning:
        After this, Hugging Face models such as BELLE-2 need to be downloaded again.
    """
    removed_items: List[str] = []

    hf_cache_dir = get_huggingface_cache_dir()

    if remove_directory(hf_cache_dir):
        removed_items.append(str(hf_cache_dir))

    return removed_items


def cleanup_all_model_disk_caches() -> List[str]:
    """
    Remove all known local model cache directories used by this app.

    This includes:
        - openai-whisper cache
        - Hugging Face cache
    """
    removed_items: List[str] = []

    removed_items.extend(cleanup_whisper_model_cache())
    removed_items.extend(cleanup_huggingface_model_cache())

    return removed_items