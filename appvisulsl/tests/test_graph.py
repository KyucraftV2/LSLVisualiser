from appvisulsl.graph import create_graph


def test_graph():
    assert create_graph("Numbers", [0.0, 0.1], [1, 2]).startswith(b"\x89PNG")


def test_graph_of_strings():
    assert create_graph("Markers", [0.0, 0.1], ["start", "stop"]).startswith(b"\x89PNG")


def test_graph_without_data():
    assert create_graph("Empty", [], []).startswith(b"\x89PNG")
