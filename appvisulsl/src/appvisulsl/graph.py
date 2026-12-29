"""
Creation of the graph images
"""
import io
import threading

import matplotlib
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

MAX_POINTS = 2000  # more points than the width of the image are not visible, but slow to draw

# A "$" in the name of a stream or in a marker is not a formula
matplotlib.rcParams["text.parse_math"] = False

# Matplotlib is not made to be used by several threads at the same time
_lock = threading.Lock()


def reduce_points(timestamps, values):
    """
    Keep at most MAX_POINTS points: the minimum and the maximum of each interval, so the peaks stay visible
    """
    timestamps, values = np.asarray(timestamps), np.asarray(values)
    if len(values) <= MAX_POINTS or values.dtype.kind not in "iuf":
        return timestamps, values

    kept = set()
    bounds = np.linspace(0, len(values), MAX_POINTS // 2 + 1, dtype=int)
    for start, end in zip(bounds[:-1], bounds[1:]):
        interval = values[start:end]
        missing = np.isnan(interval)
        kept.add(start + int(np.argmin(np.where(missing, np.inf, interval))))
        kept.add(start + int(np.argmax(np.where(missing, -np.inf, interval))))
    indexes = sorted(kept)
    return timestamps[indexes], values[indexes]


def create_graph(name: str, timestamps, values) -> bytes:
    """
    :param name: name of the stream
    :param timestamps: timestamps of the values
    :param values: values of the stream
    :return: the graph, as a PNG image
    """
    with _lock:
        return _draw(name, *reduce_points(timestamps, values))


def _draw(name: str, timestamps, values) -> bytes:
    figure = Figure()
    FigureCanvasAgg(figure)
    axes = figure.add_subplot()
    axes.plot(timestamps, values)
    axes.set_xlabel("timestamp")
    axes.set_ylabel("value")
    axes.set_title("Graph of the stream " + name)

    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    return buffer.getvalue()
