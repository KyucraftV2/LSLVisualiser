"""
Parts of the interface
"""
import asyncio

import toga
from toga.style import Pack
from toga.style.pack import COLUMN

from appvisulsl.graph import create_graph
from appvisulsl.streams import StreamRecorder

GRAPH_PERIOD = 3  # seconds between two generations of the graphs


class Panel(toga.Box):
    """
    Column of widgets, whose content can be replaced. It is empty at first
    """

    def __init__(self):
        super().__init__(style=Pack(direction=COLUMN))

    def show(self, *widgets):
        """
        Replace the content of the panel
        """
        self.clear()
        self.add(*widgets)


class TaskPanel(Panel):
    """
    Button which starts a background task, replaced by a button which stops it while the task is active
    """

    def __init__(self, start_text: str, stop_text: str, job, on_error):
        """
        :param job: coroutine function to run in the background
        :param on_error: coroutine function called with the exception, if the job fails
        """
        super().__init__()
        self._job = job
        self._on_error = on_error
        self._task = None
        self._start_button = toga.Button(start_text, on_press=self._start)
        self._stop_button = toga.Button(stop_text, on_press=self._stop)

    def _start(self, widget):
        self.show(self._stop_button)
        self._task = asyncio.create_task(self._run())

    async def _run(self):
        """
        Run the job, and show the start button if it ends by itself
        """
        error = None
        try:
            await self._job()
        except Exception as exception:
            error = exception
        self._task = None
        self.show(self._start_button)
        if error is not None:
            await self._on_error(error)

    def _stop(self, widget):
        self.reset()

    def reset(self):
        """
        Stop the task if it is active, and show the start button
        """
        if self._task is not None:
            self._task.cancel()
            self._task = None
        self.show(self._start_button)


class PreferencePanel(Panel):
    """
    Choice of the only stream to display
    """

    def __init__(self, on_choose):
        """
        :param on_choose: coroutine function called with the name entered by the user
        """
        super().__init__()
        self._on_choose = on_choose
        self._open_button = toga.Button("Preference", on_press=self._open)
        self._name_input = toga.TextInput(placeholder="Enter the name of the stream")
        self._confirm_button = toga.Button("Confirm", on_press=self._confirm)
        self._back_button = toga.Button("Back", on_press=self._back)

    def _open(self, widget):
        self.show(self._name_input, self._confirm_button, self._back_button)

    async def _confirm(self, widget):
        await self._on_choose(self._name_input.value)

    def _back(self, widget):
        self.reset()

    def reset(self):
        """
        Hide the choice, and show the button which opens it
        """
        self.show(self._open_button)


class GraphPanel(Panel):
    """
    Graphs of the streams
    """

    def __init__(self):
        super().__init__()
        self._graphs = []  # (stream, ImageView) displayed

    def show_streams(self, streams: list[StreamRecorder]):
        """
        Display an empty image for each stream, until the next generation of the graphs
        """
        self._graphs = [
            (stream, toga.ImageView(style=Pack(width=300, height=300))) for stream in streams
        ]
        self.show(*(view for _, view in self._graphs))

    async def keep_updated(self):
        """
        Regenerate the graphs every GRAPH_PERIOD seconds
        """
        while True:
            for stream, view in self._graphs:
                # The drawing is slow, so it is done outside the interface thread, on a copy of the values
                image = await asyncio.to_thread(
                    create_graph, stream.name, list(stream.timestamps), list(stream.values))
                view.image = toga.Image(image)
            await asyncio.sleep(GRAPH_PERIOD)
