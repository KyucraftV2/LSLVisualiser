import asyncio
import time
import uuid

import pytest
from pylsl import StreamInfo, StreamOutlet, cf_string, resolve_byprop
from pylsl.util import LostError, TimeoutError

from appvisulsl import streams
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


def test_old_values_are_removed_when_the_clock_goes_back(create_stream):
    outlet, recorder = create_stream("Clock", window=2.0)
    connect(outlet, recorder)
    for i in range(3):
        outlet.push_sample([i, 0], 100000 + i)
    assert pull_until(recorder, 3) == 3
    for i in range(5):
        outlet.push_sample([i + 10, 0], 10 + i)
    assert pull_until(recorder, 5) == 5
    assert list(recorder.values) == [12, 13, 14]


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


def test_stream_lost_is_reported(create_stream, monkeypatch):
    monkeypatch.setattr(streams, "SILENCE_DELAY", 0.5)
    source_id = uuid.uuid4().hex
    outlet = StreamOutlet(StreamInfo("Lost", "EEG", 1, 100, "float32", source_id))
    recorder = StreamRecorder(resolve_byprop("source_id", source_id, timeout=10)[0])

    async def record():
        nonlocal outlet
        task = asyncio.create_task(recorder.record())
        while not outlet.have_consumers():
            await asyncio.sleep(0.01)
        outlet = None
        await asyncio.wait_for(task, 15)

    with pytest.raises(LostError):
        asyncio.run(record())


def test_silent_stream_is_not_lost(create_stream, monkeypatch):
    monkeypatch.setattr(streams, "SILENCE_DELAY", 0.1)
    outlet, recorder = create_stream("Silent")

    async def record():
        task = asyncio.create_task(recorder.record())
        await asyncio.sleep(4)
        assert not task.done()
        outlet.push_sample([3, 0])
        while not recorder.values:
            await asyncio.sleep(0.01)
        task.cancel()

    asyncio.run(asyncio.wait_for(record(), 15))
    assert list(recorder.values) == [3]


def test_stop_during_the_connection(create_stream):
    outlet, recorder = create_stream("Quick")

    async def record():
        task = asyncio.create_task(recorder.record())
        await asyncio.sleep(0)  # the connection starts in its thread
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(record())  # it waits for the end of the thread
    assert recorder._inlet is None
    end = time.monotonic() + 5
    while outlet.have_consumers() and time.monotonic() < end:
        time.sleep(0.05)
    assert not outlet.have_consumers()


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
