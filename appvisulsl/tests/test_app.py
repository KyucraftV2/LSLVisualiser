import time
import uuid

import pytest
from pylsl import StreamInfo, StreamOutlet, cf_string, resolve_byprop
from pylsl.util import TimeoutError

from appvisulsl.graph import createGraph
from appvisulsl.streams import StreamRecorder, getStream


@pytest.fixture
def createStream():
    """Send a real LSL stream, and give its outlet and its recorder"""
    outlets = []

    def create(name, channelFormat="float32", window=6.0):
        sourceId = uuid.uuid4().hex
        outlet = StreamOutlet(StreamInfo(name, "EEG", 2, 100, channelFormat, sourceId))
        outlets.append(outlet)
        found = resolve_byprop("source_id", sourceId, timeout=10)
        assert found, "The stream has not been found"
        return outlet, StreamRecorder(found[0], window)

    yield create
    outlets.clear()


def connect(outlet, recorder):
    recorder.connect()
    assert outlet.wait_for_consumers(10)


def pullUntil(recorder, nbSamples):
    end = time.monotonic() + 10
    received = 0
    while received < nbSamples and time.monotonic() < end:
        received += recorder.pull()
        time.sleep(0.01)
    return received


def test_streams_keep_their_own_values(createStream):
    outletA, recorderA = createStream("A")
    outletB, recorderB = createStream("B")
    connect(outletA, recorderA)
    connect(outletB, recorderB)
    for i in range(5):
        outletA.push_sample([i, -1])
        outletB.push_sample([i + 100, -1])

    assert pullUntil(recorderA, 5) == 5
    assert pullUntil(recorderB, 5) == 5
    assert list(recorderA.tabVal) == [0, 1, 2, 3, 4]
    assert list(recorderB.tabVal) == [100, 101, 102, 103, 104]


def test_pull_does_not_wait_for_data(createStream):
    outlet, recorder = createStream("Silent")
    connect(outlet, recorder)
    start = time.monotonic()
    assert recorder.pull() == 0
    assert time.monotonic() - start < 0.5


def test_old_values_are_removed(createStream):
    outlet, recorder = createStream("Window", window=2.0)
    connect(outlet, recorder)
    now = time.monotonic()
    for i in range(5):
        outlet.push_sample([i, 0], now + i)
    pullUntil(recorder, 5)
    assert list(recorder.tabVal) == [2, 3, 4]


def test_record_can_be_restarted(createStream):
    outlet, recorder = createStream("Restart")
    connect(outlet, recorder)
    recorder.close()
    connect(outlet, recorder)
    outlet.push_sample([7, 0])
    assert pullUntil(recorder, 1) == 1
    assert list(recorder.tabVal) == [7]


def test_stream_gone_before_the_record():
    sourceId = uuid.uuid4().hex
    outlet = StreamOutlet(StreamInfo("Gone", "EEG", 1, 100, "float32", sourceId))
    found = resolve_byprop("source_id", sourceId, timeout=10)
    del outlet
    with pytest.raises(TimeoutError):
        StreamRecorder(found[0]).connect(timeout=0.5)


def test_stream_gone_during_the_record():
    sourceId = uuid.uuid4().hex
    outlet = StreamOutlet(StreamInfo("Gone", "EEG", 1, 100, "float32", sourceId))
    recorder = StreamRecorder(resolve_byprop("source_id", sourceId, timeout=10)[0])
    connect(outlet, recorder)
    outlet.push_sample([1])
    assert pullUntil(recorder, 1) == 1
    del outlet
    time.sleep(0.5)
    start = time.monotonic()
    assert recorder.pull() == 0
    assert time.monotonic() - start < 0.5


def test_string_stream(createStream):
    outlet, recorder = createStream("Markers", cf_string)
    connect(outlet, recorder)
    outlet.push_sample(["start", ""])
    pullUntil(recorder, 1)
    assert list(recorder.tabVal) == ["start"]
    assert createGraph("Markers", recorder.tabTimestamp, recorder.tabVal).startswith(b"\x89PNG")


def test_graph_without_data():
    assert createGraph("Empty", [], []).startswith(b"\x89PNG")


def test_get_stream(createStream):
    _, recorderA = createStream("A")
    _, recorderB = createStream("B")
    assert getStream([recorderA, recorderB], "B") == 1
    with pytest.raises(ValueError):
        getStream([recorderA, recorderB], "C")
