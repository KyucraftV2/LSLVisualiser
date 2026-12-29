"""
Reception of the data sent by the LSL streams
"""
import asyncio
import time
from collections import deque

from pylsl import StreamInlet, resolve_streams
from pylsl.util import LostError

RECORD_PERIOD = 0.05  # seconds between two readings of a stream
SILENCE_DELAY = 5.0  # seconds without data before checking that a stream still exists


class StreamRecorder:
    """
    Keep the latest values of the first channel of an LSL stream
    """

    def __init__(self, stream_info, window: float = 6.0):
        """
        :param stream_info: LSL stream found by resolve_streams
        :param window: duration in seconds of the data to keep
        """
        self.stream_info = stream_info
        self.name = stream_info.name()
        self.window = window
        self.timestamps = deque()
        self.values = deque()
        self._inlet = None

    async def record(self):
        """
        Record the stream until the task is cancelled
        :raise pylsl.util.TimeoutError, pylsl.util.LostError: the stream is no longer available
        """
        try:
            # The inlet is stored here and not in the thread: if the task is cancelled during the connection,
            # the inlet is forgotten, which closes it
            self._inlet = await asyncio.to_thread(self._open_inlet)
            last_reception = time.monotonic()
            while True:
                if self.pull():
                    last_reception = time.monotonic()
                elif time.monotonic() - last_reception > SILENCE_DELAY:
                    # liblsl tries to reconnect to a lost stream without telling it. A stream can also be
                    # silent for a long time, like the markers, so it is searched on the network
                    available = await asyncio.to_thread(self._is_available)
                    if not self.pull() and not available:
                        raise LostError(f"The stream {self.name} has been lost")
                    last_reception = time.monotonic()
                await asyncio.sleep(RECORD_PERIOD)
        finally:
            self.close()

    def connect(self, timeout: float = 5.0):
        """
        Connect to the stream. It waits for the answer of the stream, so it must not be called from the
        interface thread
        :param timeout: maximum waiting time in seconds
        """
        self._inlet = self._open_inlet(timeout)

    def pull(self) -> int:
        """
        Get the samples received since the last call, without waiting. The stream must be connected
        :return: the number of samples received
        """
        count = 0
        while True:
            samples, timestamps = self._inlet.pull_chunk(timeout=0.0)
            if not timestamps:
                break
            count += len(timestamps)
            self.timestamps.extend(timestamps)
            self.values.extend(sample[0] for sample in samples)
        self._remove_old_values()
        return count

    def close(self):
        """
        Disconnect from the stream, the values already received are kept
        """
        self._inlet = None

    def _open_inlet(self, timeout: float = 5.0) -> StreamInlet:
        inlet = StreamInlet(self.stream_info)
        # Without this call, the first pull_chunk would wait forever if the stream no longer exists
        inlet.open_stream(timeout)
        return inlet

    def _is_available(self) -> bool:
        """
        Search the stream on the network. It takes two seconds, so it must not be called from the interface
        thread
        """
        def identity(info):
            # The uid changes when the sender restarts, not the source_id
            return (info.name(), info.source_id()) if info.source_id() else info.uid()

        return any(identity(info) == identity(self.stream_info) for info in resolve_streams(2.0))

    def _remove_old_values(self):
        """
        Remove the values outside the window. They can also be in the future, if the clock of the sender went
        back (after a restart for example)
        """
        while self.timestamps and abs(self.timestamps[-1] - self.timestamps[0]) > self.window:
            self.timestamps.popleft()
            self.values.popleft()


def find_stream(streams: list[StreamRecorder], name: str) -> StreamRecorder | None:
    """
    :return: the first stream with this name, None if there isn't one
    """
    return next((stream for stream in streams if stream.name == name), None)
