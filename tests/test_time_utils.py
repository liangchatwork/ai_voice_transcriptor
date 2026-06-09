from app.utils.time_utils import seconds_to_srt_time


def test_seconds_to_srt_time():
    assert seconds_to_srt_time(0) == "00:00:00,000"
    assert seconds_to_srt_time(1.25) == "00:00:01,250"
    assert seconds_to_srt_time(61.5) == "00:01:01,500"
    assert seconds_to_srt_time(3661.5) == "01:01:01,500"