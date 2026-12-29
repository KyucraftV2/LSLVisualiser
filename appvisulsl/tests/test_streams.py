import time
import uuid

import pytest
from pylsl import StreamInfo, StreamOutlet, cf_string, resolve_byprop
from pylsl.util import TimeoutError

from appvisulsl.streams import StreamRecorder, find_stream


@pytest.fixture
def create_stream():
    """Send a real LSL stream, and give its outlet and its recorder"""
    outlets = []

    def create(name, channel_format="float32", window=6.0):
        source_id = uuid.uuid4().hex
        outlet = StreamOutlet(StreamInfo(name, "EEG", 2, 100, channel_format, source_id))
        outlets.append(outlet)
        found = resolve_byprop("source_id", source_id, timeout=10)
        assert found, "The stream has not been found"
        return outlet, StreamRecorder(found[0], window)

    yield create
    outlets.clear()


def connect(outlet, recorder):
    recorder.connect()
    assert outlet.wait_for_consumers(10)


def pull_until(recorder, count):
    end = time.monotonic() + 10
    received = 0
    while received < count and time.monotonic() < end:
        received += recorder.pull()
        time.sleep(0.01)
    return received


def test_streams_keep_their_own_values(create_stream):
    outlet_a, recorder_a = create_stream("A")
    outlet_b, recorder_b = create_stream("B")
    connect(outlet_a, recorder_a)
    connect(outlet_b, recorder_b)
    for i in range(5):
        outlet_a.push_sample([i, -1])
        outlet_b.push_sample([i + 100, -1])

    assert pull_until(recorder_a, 5) == 5
    assert pull_until(recorder_b, 5) == 5
    assert list(recorder_a.values) == [0, 1, 2, 3, 4]
    assert list(recorder_b.values) == [100, 101, 102, 103, 104]


def test_pull_does_not_wait_for_data(create_stream):
    outlet, recorder = create_stream("Silent")
    connect(outlet, recorder)
    start = time.monotonic()
    assert recorder.pull() == 0
    assert time.monotonic() - start < 0.5


def test_old_values_are_removed(create_stream):
    outlet, recorder = create_stream("Window", window=2.0)
    connect(outlet, recorder)
    now = time.monotonic()
    for i in range(5):
        outlet.push_sample([i, 0], now + i)
    pull_until(recorder, 5)
    assert list(recorder.values) == [2, 3, 4]


def test_record_can_be_restarted(create_stream):
    outlet, recorder = create_stream("Restart")
    connect(outlet, recorder)
    recorder.close()
    connect(outlet, recorder)
    outlet.push_sample([7, 0])
    assert pull_until(recorder, 1) == 1
    assert list(recorder.values) == [7]


def test_stream_gone_before_the_record():
    source_id = uuid.uuid4().hex
    outlet = StreamOutlet(StreamInfo("Gone", "EEG", 1, 100, "float32", source_id))
    found = resolve_byprop("source_id", source_id, timeout=10)
    del outlet
    with pytest.raises(TimeoutError):
        StreamRecorder(found[0]).connect(timeout=0.5)


def test_stream_gone_during_the_record():
    source_id = uuid.uuid4().hex
    outlet = StreamOutlet(StreamInfo("Gone", "EEG", 1, 100, "float32", source_id))
    recorder = StreamRecorder(resolve_byprop("source_id", source_id, timeout=10)[0])
    connect(outlet, recorder)
    outlet.push_sample([1])
    assert pull_until(recorder, 1) == 1
    del outlet
    time.sleep(0.5)
    start = time.monotonic()
    assert recorder.pull() == 0
    assert time.monotonic() - start < 0.5


def test_string_stream(create_stream):
    outlet, recorder = create_stream("Markers", cf_string)
    connect(outlet, recorder)
    outlet.push_sample(["start", ""])
    pull_until(recorder, 1)
    assert list(recorder.values) == ["start"]


def test_find_stream(create_stream):
    _, recorder_a = create_stream("A")
    _, recorder_b = create_stream("B")
    assert find_stream([recorder_a, recorder_b], "B") is recorder_b
    assert find_stream([recorder_a, recorder_b], "C") is None
