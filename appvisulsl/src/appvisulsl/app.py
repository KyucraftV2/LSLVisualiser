"""
Visualisation of the data sent by LSL (Lab Streaming Layer) streams
"""
import asyncio

import toga
from pylsl import resolve_streams
from pylsl.util import LostError, TimeoutError
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

from appvisulsl.streams import StreamRecorder, find_stream
from appvisulsl.widgets import GraphPanel, PreferencePanel, TaskPanel


class AppLSLVisu(toga.App):

    def startup(self):
        """
        Construct and show the Toga application
        """
        self.streams = []  # StreamRecorder of each stream found

        self.search_button = toga.Button("Get all LSL streams", on_press=self.search_streams)
        self.preference_panel = PreferencePanel(on_choose=self.choose_stream)
        self.graph_panel = GraphPanel()
        self.graph_task = TaskPanel(
            "Start visualisation", "Stop generating graph", self.graph_panel.keep_updated,
            on_error=self.show_error)
        self.record_task = TaskPanel(
            "Start recording LSL", "Stop record", self.record_streams, on_error=self.show_error)

        search_box = toga.Box(style=Pack(direction=COLUMN), children=[self.search_button])
        content = toga.Box(style=Pack(direction=COLUMN), children=[
            toga.Box(style=Pack(direction=ROW), children=[search_box, self.preference_panel]),
            toga.Box(style=Pack(direction=ROW), children=[self.graph_task, self.record_task]),
            self.graph_panel,
        ])

        self.main_window = toga.MainWindow(title=self.formal_name)
        self.main_window.content = toga.ScrollContainer(content=content)
        self.main_window.show()

    async def search_streams(self, widget):
        """
        Find all the streams, and show the buttons to use them
        """
        self.search_button.enabled = False
        try:
            # The search blocks for one second, so it is done outside the interface thread
            streams_info = await asyncio.to_thread(resolve_streams)
        finally:
            self.search_button.enabled = True

        self.record_task.reset()
        self.graph_task.reset()
        self.streams = [StreamRecorder(info) for info in streams_info]
        self.graph_panel.show_streams(self.streams)
        self.preference_panel.reset()

        if self.streams:
            message = f"List of stream found :\n{self.list_names()}"
        else:
            message = "No streams found"
        await self.show_message("Information", message)

    async def choose_stream(self, name: str):
        """
        Display only the stream with this name
        """
        if not self.streams:
            await self.show_message(
                "Error", "No streams detected, please retry \"Get all LSL streams\"")
            return

        stream = find_stream(self.streams, name)
        if stream is None:
            await self.show_message(
                "Error",
                f"The stream has not been found, please try again\nList stream :\n{self.list_names()}")
            return

        self.graph_panel.show_streams([stream])
        self.preference_panel.reset()
        await self.show_message("Success", "The stream has been found")

    async def record_streams(self):
        """
        Record all the streams at the same time
        """
        await asyncio.gather(*(self.record_stream(stream) for stream in self.streams))

    async def record_stream(self, stream: StreamRecorder):
        """
        Record one stream, and warn the user if it disappears
        """
        try:
            await stream.record()
        except (TimeoutError, LostError):
            await self.show_message("Error", f"The stream {stream.name} is no longer available")
        except Exception as error:
            # The other streams must still be recorded
            await self.show_error(error)

    async def show_error(self, error: Exception):
        """
        Show an unexpected error
        """
        await self.show_message("Error", f"An unexpected error occurred: {error!r}")

    def list_names(self) -> str:
        """
        :return: the names of the streams found, one by line
        """
        return "".join(f"- {stream.name}\n" for stream in self.streams)

    async def show_message(self, title: str, message: str):
        """
        Show a dialog, and wait for the user to close it
        """
        await self.main_window.dialog(toga.InfoDialog(title, message))


def main():
    return AppLSLVisu()
