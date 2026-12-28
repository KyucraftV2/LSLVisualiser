"""
Creation of the graph images
"""
import io

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


def createGraph(name: str, tabTimestamp, tabVal) -> bytes:
    """
    :param name: name of the stream
    :param tabTimestamp: timestamps of the values
    :param tabVal: values of the stream
    :return : the graph, as a PNG image
    """
    figure = Figure()
    FigureCanvasAgg(figure)
    axes = figure.add_subplot()
    axes.plot(list(tabTimestamp), list(tabVal))
    axes.set_xlabel("timestamp")
    axes.set_ylabel("value")
    axes.set_title("Graph of the stream " + name)

    buf = io.BytesIO()
    figure.savefig(buf, format="png")
    return buf.getvalue()
