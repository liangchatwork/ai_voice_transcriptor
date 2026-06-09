from app.core.audio_utils import (
    check_ffmpeg_available,
    check_ffprobe_available,
    is_supported_media_file,
)


def test_supported_media_file():
    assert is_supported_media_file("test.mp3") is True
    assert is_supported_media_file("test.wav") is True
    assert is_supported_media_file("test.m4a") is True
    assert is_supported_media_file("test.mp4") is True
    assert is_supported_media_file("test.mov") is True

    assert is_supported_media_file("test.txt") is False
    assert is_supported_media_file("test.pdf") is False


def test_ffmpeg_available():
    assert check_ffmpeg_available() is True


def test_ffprobe_available():
    assert check_ffprobe_available() is True