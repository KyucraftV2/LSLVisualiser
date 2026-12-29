"""
Tests of the interface as the user sees it: the buttons pressed, the graphs displayed, the dialogs shown
"""
import asyncio
import threading
import time

import pytest
import toga
from pylsl import StreamInfo, StreamOutlet, resolve_byprop

from appvisulsl import app as app_module
from appvisulsl import widgets
from appvisulsl.graph import create_graph

GET_STREAMS = "Get all LSL streams"
START_GRAPH = "Start visualisation"
STOP_GRAPH = "Stop generating graph"
START_RECORD = "Start recording LSL"
STOP_RECORD = "Stop record"
PREFERENCE = "Preference"
CONFIRM = "Confirm"
BACK = "Back"


class User:
    """Someone who uses the application through its widgets"""

    def __init__(self):
        self.app = app_module.AppLSLVisu("appvisulsl", "com.example.appvisulsl")
        self.dialogs = []  # (title, message) of the dialogs shown
        self.app.main_window.dialog = self.read_dialog

    async def read_dialog(self, dialog):
        self.dialogs.append(dialog)

    def widgets(self, kind):
        """The widgets of this kind currently displayed, in order"""
        def search(widget):
            if isinstance(widget, kind):
                yield widget
            for child in widget.children:
                yield from search(child)

        return list(search(self.app.main_window.content.content))

    @property
    def buttons(self):
        return [button.text for button in self.widgets(toga.Button)]

    @property
    def images(self):
        return [view.image for view in self.widgets(toga.ImageView)]

    async def press(self, text):
        [button] = [button for button in self.widgets(toga.Button) if button.text == text]
        result = button.on_press()
        if result is not None:
            await result

    async def choose(self, name):
        await self.press(PREFERENCE)
        [text_input] = self.widgets(toga.TextInput)
        text_input.value = name
        await self.press(CONFIRM)

    async def wait_for(self, condition):
        end = time.monotonic() + 10
        while not condition():
            assert time.monotonic() < end, "Nothing happened"
            await asyncio.sleep(0.01)


@pytest.fixture
def network(monkeypatch):
    """The LSL streams of the network, by name. They are real, but those of the other computers are ignored"""
    outlets = {}

    def resolve_streams():
        return [resolve_byprop("source_id", f"test-{name}", timeout=10)[0] for name in outlets]

    monkeypatch.setattr(app_module, "resolve_streams", resolve_streams)
    monkeypatch.setattr(toga, "InfoDialog", lambda title, message: (title, message))
    yield outlets
    outlets.clear()


def add_stream(network, name):
    network[name] = StreamOutlet(StreamInfo(name, "EEG", 1, 100, "float32", f"test-{name}"))


def scenario(function):
    """Run an asynchronous test"""
    def test(network):
        async def run():
            user = User()
            await function(user, network)
            # Let the tasks of the application finish cleanly
            tasks = asyncio.all_tasks() - {asyncio.current_task()}
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

        asyncio.run(run())

    test.__name__ = function.__name__
    return test


@scenario
async def test_only_the_search_is_offered_at_startup(user, network):
    assert user.buttons == [GET_STREAMS]
    assert user.images == []


@scenario
async def test_no_streams(user, network):
    await user.press(GET_STREAMS)
    assert user.dialogs == [("Information", "No streams found")]
    assert user.buttons == [GET_STREAMS, PREFERENCE, START_GRAPH, START_RECORD]

    await user.choose("A")
    assert user.dialogs[1:] == [
        ("Error", 'No streams detected, please retry "Get all LSL streams"')]


@scenario
async def test_streams_found(user, network):
    add_stream(network, "A")
    add_stream(network, "B")
    await user.press(GET_STREAMS)
    assert user.dialogs == [("Information", "List of stream found :\n- A\n- B\n")]
    assert user.images == [None, None]
    assert user.widgets(toga.Button)[0].enabled


@scenario
async def test_search_button_is_disabled_during_the_search(user, network):
    search = asyncio.create_task(user.press(GET_STREAMS))
    [button] = user.widgets(toga.Button)
    await user.wait_for(lambda: not button.enabled or search.done())
    await search
    assert button.enabled


@scenario
async def test_graphs(user, network):
    add_stream(network, "A")
    add_stream(network, "B")
    await user.press(GET_STREAMS)

    await user.press(START_GRAPH)
    assert user.buttons == [GET_STREAMS, PREFERENCE, STOP_GRAPH, START_RECORD]
    await user.wait_for(lambda: None not in user.images)
    images = user.images

    await user.press(STOP_GRAPH)
    assert user.buttons == [GET_STREAMS, PREFERENCE, START_GRAPH, START_RECORD]
    assert user.images == images


@scenario
async def test_record_is_displayed(user, network):
    add_stream(network, "A")
    await user.press(GET_STREAMS)
    await user.press(START_GRAPH)
    await user.wait_for(lambda: None not in user.images)
    empty = user.images[0].data
    await user.press(STOP_GRAPH)

    await user.press(START_RECORD)
    assert user.buttons == [GET_STREAMS, PREFERENCE, START_GRAPH, STOP_RECORD]
    await user.wait_for(network["A"].have_consumers)
    network["A"].push_sample([1])
    network["A"].push_sample([2])
    await asyncio.sleep(0.5)
    await user.press(STOP_RECORD)
    assert user.buttons == [GET_STREAMS, PREFERENCE, START_GRAPH, START_RECORD]
    await user.wait_for(lambda: not network["A"].have_consumers())

    old = user.images[0]
    await user.press(START_GRAPH)
    await user.wait_for(lambda: user.images[0] is not old)
    assert user.images[0].data != empty


@scenario
async def test_stream_gone(user, network):
    add_stream(network, "Gone")
    await user.press(GET_STREAMS)
    network.clear()
    await user.press(START_RECORD)
    await user.wait_for(lambda: len(user.dialogs) == 2)
    assert user.dialogs[1] == ("Error", "The stream Gone is no longer available")
    await user.wait_for(lambda: START_RECORD in user.buttons)


@scenario
async def test_graph_error(user, network):
    add_stream(network, "A")
    await user.press(GET_STREAMS)
    user.app.streams[0].timestamps.append(0)  # a timestamp without value can't be drawn
    await user.press(START_GRAPH)
    await user.wait_for(lambda: len(user.dialogs) == 2)
    assert user.dialogs[1][1].startswith("An unexpected error occurred: ValueError")
    assert START_GRAPH in user.buttons


@scenario
async def test_interface_is_not_blocked_by_the_graphs(user, network):
    drawing, finish = threading.Event(), threading.Event()

    def slow_graph(*args):
        drawing.set()
        assert finish.wait(5), "The interface is blocked"
        return create_graph(*args)

    add_stream(network, "A")
    await user.press(GET_STREAMS)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(widgets, "create_graph", slow_graph)
        await user.press(START_GRAPH)
        await user.wait_for(drawing.is_set)
        finish.set()
        await user.wait_for(lambda: None not in user.images)


@scenario
async def test_choose_a_stream(user, network):
    add_stream(network, "A")
    add_stream(network, "B")
    await user.press(GET_STREAMS)

    await user.choose("C")
    assert user.dialogs[1:] == [
        ("Error", "The stream has not been found, please try again\nList stream :\n- A\n- B\n")]
    assert user.buttons == [GET_STREAMS, CONFIRM, BACK, START_GRAPH, START_RECORD]
    assert len(user.images) == 2

    await user.press(BACK)
    await user.choose("B")
    assert user.dialogs[2:] == [("Success", "The stream has been found")]
    assert user.buttons == [GET_STREAMS, PREFERENCE, START_GRAPH, START_RECORD]
    assert len(user.images) == 1

    # A new search displays all the streams again
    await user.press(GET_STREAMS)
    assert len(user.images) == 2


@scenario
async def test_search_stops_the_tasks(user, network):
    add_stream(network, "A")
    await user.press(GET_STREAMS)
    await user.press(START_GRAPH)
    await user.press(START_RECORD)
    await user.wait_for(network["A"].have_consumers)
    await user.press(GET_STREAMS)
    assert user.buttons == [GET_STREAMS, PREFERENCE, START_GRAPH, START_RECORD]
    await user.wait_for(lambda: not network["A"].have_consumers())
