import math

from appvisulsl.graph import MAX_POINTS, create_graph, reduce_points


def test_graph():
    assert create_graph("Numbers", [0.0, 0.1], [1, 2]).startswith(b"\x89PNG")


def test_graph_of_strings():
    assert create_graph("Markers", [0.0, 0.1], ["start", "stop"]).startswith(b"\x89PNG")


def test_graph_without_data():
    assert create_graph("Empty", [], []).startswith(b"\x89PNG")


def test_graph_with_dollars_in_the_name():
    assert create_graph("cost_$x_$", [0.0], [1]).startswith(b"\x89PNG")


def test_reduce_points_keeps_the_peaks():
    count = 60000
    values = [0.0] * count
    values[12345] = 50.0
    values[23456] = -50.0
    values[34567] = math.nan
    timestamps, reduced = reduce_points([i / 10000 for i in range(count)], values)
    assert len(timestamps) == len(reduced) <= MAX_POINTS
    assert list(timestamps) == sorted(timestamps)
    assert reduced.max() == 50 and timestamps[reduced.argmax()] == 1.2345
    assert reduced.min() == -50 and timestamps[reduced.argmin()] == 2.3456


def test_reduce_points_keeps_small_graphs_and_strings():
    assert list(reduce_points([0, 1], [5, 6])[1]) == [5, 6]
    count = MAX_POINTS + 1
    assert len(reduce_points(range(count), ["a"] * count)[1]) == count
