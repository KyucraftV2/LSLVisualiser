"""
Visualisation of the data sent by LSL (Lab Streaming Layer) streams
"""
import asyncio

import toga
from pylsl import resolve_streams
from pylsl.util import LostError, TimeoutError
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

from appvisulsl.graph import createGraph
from appvisulsl.streams import StreamRecorder, getStream

GRAPH_PERIOD = 3  # seconds between two generations of the graphs
RECORD_PERIOD = 0.05  # seconds between two readings of the streams


class AppLSLVisu(toga.App):

    def startup(self):
        """
        Construct and show the Toga application.
        """
        self.tabStreams = []  # StreamRecorder of each stream found
        self.streamChoose = None  # the only stream to display, None for all of them
        self.listImgGraph = []  # (stream, ImageView) displayed
        self.taskGraph = None
        self.taskRecord = None

        # Create boxes
        self.mainBox = toga.Box(style=Pack(direction=COLUMN))
        self.boxButtonGraph = toga.Box(style=Pack(direction=COLUMN))
        self.boxButtonRecord = toga.Box(style=Pack(direction=COLUMN))
        self.boxButtonGetStream = toga.Box(style=Pack(direction=COLUMN))
        self.boxButtonPreference = toga.Box(style=Pack(direction=COLUMN))
        self.bigBoxButtonOne = toga.Box(style=Pack(direction=ROW))
        self.bigBoxButtonTwo = toga.Box(style=Pack(direction=ROW))
        self.boxGraph = toga.Box(style=Pack(direction=COLUMN))

        # Create the buttons
        self.buttonGetStream = toga.Button("Get all LSL streams", on_press=self.getStreams)
        self.buttonGraph = toga.Button("Start visualisation", on_press=self.startGraph)
        self.buttonStopGraph = toga.Button("Stop generating graph", on_press=self.stopGraph)
        self.buttonRecord = toga.Button("Start recording LSL", on_press=self.startRecord)
        self.buttonStopRecord = toga.Button("Stop record", on_press=self.stopRecord)
        self.buttonPreference = toga.Button("Preference", on_press=self.preference)

        # Create the widgets of the preference
        self.textInput = toga.TextInput(placeholder="Enter the name of the stream")
        self.buttonConfirm = toga.Button("Confirm", on_press=self.chooseStream)
        self.buttonBack = toga.Button("Back", on_press=self.backPreference)

        # Add the boxes to the main box
        self.boxButtonGetStream.add(self.buttonGetStream)
        self.bigBoxButtonOne.add(self.boxButtonGetStream, self.boxButtonPreference)
        self.bigBoxButtonTwo.add(self.boxButtonGraph, self.boxButtonRecord)
        self.mainBox.add(self.bigBoxButtonOne, self.bigBoxButtonTwo, self.boxGraph)

        # Create the main window
        self.main_window = toga.MainWindow(title=self.formal_name)
        self.main_window.content = toga.ScrollContainer(content=self.mainBox)
        self.main_window.show()

    @staticmethod
    def setContent(box, *widgets):
        """
        Replace the content of a box
        """
        box.clear()
        box.add(*widgets)

    async def getStreams(self, widget):
        """
        Get all streams and add all button for start record, generate graph etc.
        """
        self.buttonGetStream.enabled = False
        try:
            # The search blocks for one second, so it is done outside the interface thread
            listStream = await asyncio.to_thread(resolve_streams)
        finally:
            self.buttonGetStream.enabled = True

        self.stopRecord()
        self.stopGraph()
        self.tabStreams = [StreamRecorder(stream) for stream in listStream]
        self.streamChoose = None
        self.createViews()
        self.setContent(self.boxButtonPreference, self.buttonPreference)

        if self.tabStreams:
            message = f"List of stream found :\n{self.listNames()}"
        else:
            message = "No streams found"
        await self.main_window.dialog(toga.InfoDialog("Information", message))

    def listNames(self) -> str:
        """
        :return : the names of the streams found, one by line
        """
        return "".join(f"- {stream.name}\n" for stream in self.tabStreams)

    def createViews(self):
        """
        Create an empty image for each stream to display
        """
        streams = self.tabStreams if self.streamChoose is None else [self.streamChoose]
        self.listImgGraph = [
            (stream, toga.ImageView(style=Pack(width=300, height=300))) for stream in streams
        ]
        self.setContent(self.boxGraph, *(view for _, view in self.listImgGraph))

    def startGraph(self, widget):
        """
        Start generating the graphs
        """
        self.setContent(self.boxButtonGraph, self.buttonStopGraph)
        self.taskGraph = asyncio.create_task(self.regenGraph())

    def stopGraph(self, widget=None):
        """
        Stop generating the graphs, the last ones stay displayed
        """
        if self.taskGraph is not None:
            self.taskGraph.cancel()
            self.taskGraph = None
        self.setContent(self.boxButtonGraph, self.buttonGraph)

    async def regenGraph(self):
        """
        Regenerate the graphs every GRAPH_PERIOD seconds
        """
        while True:
            for stream, view in self.listImgGraph:
                view.image = toga.Image(createGraph(stream.name, stream.tabTimestamp, stream.tabVal))
            await asyncio.sleep(GRAPH_PERIOD)

    def startRecord(self, widget):
        """
        Start recording the data of the streams
        """
        self.setContent(self.boxButtonRecord, self.buttonStopRecord)
        self.taskRecord = asyncio.create_task(self.recordData())

    def stopRecord(self, widget=None):
        """
        Stop recording the data of the streams
        """
        if self.taskRecord is not None:
            self.taskRecord.cancel()
            self.taskRecord = None
        self.setContent(self.boxButtonRecord, self.buttonRecord)

    async def recordData(self):
        """
        Record the data of all the streams at the same time
        """
        await asyncio.gather(*(self.recordStream(stream) for stream in self.tabStreams))

    async def recordStream(self, stream):
        """
        Read the data of one stream every RECORD_PERIOD seconds
        """
        try:
            await asyncio.to_thread(stream.connect)
            while True:
                stream.pull()
                await asyncio.sleep(RECORD_PERIOD)
        except (TimeoutError, LostError):
            await self.main_window.dialog(
                toga.InfoDialog("Error", f"The stream {stream.name} is no longer available"))
        finally:
            stream.close()

    def preference(self, widget):
        """
        For setting just one stream who is generated
        """
        self.setContent(self.boxButtonPreference, self.textInput, self.buttonConfirm, self.buttonBack)

    async def chooseStream(self, widget):
        """
        Method who makes all change when a stream is chosen
        """
        if not self.tabStreams:
            dialog = toga.InfoDialog("Error", "No streams detected, please retry \"Get all LSL streams\"")
        else:
            try:
                place = getStream(self.tabStreams, self.textInput.value)
            except ValueError:
                dialog = toga.InfoDialog(
                    "Error",
                    f"The stream has not been found, please try again\nList stream :\n{self.listNames()}")
            else:
                self.streamChoose = self.tabStreams[place]
                self.createViews()
                self.backPreference(widget)
                dialog = toga.InfoDialog("Success", "The stream has been found")
        await self.main_window.dialog(dialog)

    def backPreference(self, widget):
        """
        Close the preference
        """
        self.setContent(self.boxButtonPreference, self.buttonPreference)


def main():
    return AppLSLVisu()
