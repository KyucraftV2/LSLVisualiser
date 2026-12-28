"""
Reception of the data sent by the LSL streams
"""
from collections import deque

from pylsl import StreamInlet


class StreamRecorder:
    """
    Keep the latest values of the first channel of an LSL stream
    """

    def __init__(self, streamInfo, window: float = 6.0):
        """
        :param streamInfo: LSL stream found by resolve_streams
        :param window: duration in seconds of the data to keep
        """
        self.streamInfo = streamInfo
        self.name = streamInfo.name()
        self.window = window
        self.tabTimestamp = deque()
        self.tabVal = deque()
        self.inlet = None

    def connect(self, timeout: float = 5.0):
        """
        Connect to the stream. It waits for the answer of the stream, so it must not be called from the
        interface thread
        :param timeout: maximum waiting time in seconds
        """
        inlet = StreamInlet(self.streamInfo)
        # Without this call, the first pull_chunk would wait forever if the stream no longer exists
        inlet.open_stream(timeout)
        self.inlet = inlet

    def pull(self) -> int:
        """
        Get the samples received since the last call, without waiting. The stream must be connected
        :return : the number of samples received
        """
        nbSamples = 0
        while True:
            samples, timestamps = self.inlet.pull_chunk(timeout=0.0)
            if not timestamps:
                break
            nbSamples += len(timestamps)
            self.tabTimestamp.extend(timestamps)
            self.tabVal.extend(sample[0] for sample in samples)
        self.removeOldValues()
        return nbSamples

    def removeOldValues(self):
        """
        Remove the values older than the window
        """
        while self.tabTimestamp and self.tabTimestamp[-1] - self.tabTimestamp[0] > self.window:
            self.tabTimestamp.popleft()
            self.tabVal.popleft()

    def close(self):
        """
        Disconnect from the stream, the values already received are kept
        """
        self.inlet = None


def getStream(listStream: list, nameStream: str) -> int:
    """
    :param listStream: list of StreamRecorder
    :param nameStream: String of name in list
    :return : The place of the stream with the name in parameters
    """
    return [stream.name for stream in listStream].index(nameStream)
