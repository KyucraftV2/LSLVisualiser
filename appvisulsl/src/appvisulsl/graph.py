"""
Creation of the graph images
"""
import io

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


def create_graph(name: str, timestamps, values) -> bytes:
    """
    :param name: name of the stream
    :param timestamps: timestamps of the values
    :param values: values of the stream
    :return: the graph, as a PNG image
    """
    figure = Figure()
    FigureCanvasAgg(figure)
    axes = figure.add_subplot()
    axes.plot(list(timestamps), list(values))
    axes.set_xlabel("timestamp")
    axes.set_ylabel("value")
    axes.set_title("Graph of the stream " + name)

    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    return buffer.getvalue()
