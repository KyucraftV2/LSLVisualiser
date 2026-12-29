"""
Reception of the data sent by the LSL streams
"""
import asyncio
from collections import deque

from pylsl import StreamInlet

RECORD_PERIOD = 0.05  # seconds between two readings of a stream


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
            await asyncio.to_thread(self.connect)
            while True:
                self.pull()
                await asyncio.sleep(RECORD_PERIOD)
        finally:
            self.close()

    def connect(self, timeout: float = 5.0):
        """
        Connect to the stream. It waits for the answer of the stream, so it must not be called from the
        interface thread
        :param timeout: maximum waiting time in seconds
        """
        inlet = StreamInlet(self.stream_info)
        # Without this call, the first pull_chunk would wait forever if the stream no longer exists
        inlet.open_stream(timeout)
        self._inlet = inlet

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

    def _remove_old_values(self):
        """
        Remove the values older than the window
        """
        while self.timestamps and self.timestamps[-1] - self.timestamps[0] > self.window:
            self.timestamps.popleft()
            self.values.popleft()


def find_stream(streams: list[StreamRecorder], name: str) -> StreamRecorder | None:
    """
    :return: the first stream with this name, None if there isn't one
    """
    return next((stream for stream in streams if stream.name == name), None)
