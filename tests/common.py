"""What the tests share: a small made-up scroll and the app on a free port with a data folder of its own."""

import contextlib
import json
import os
import shutil
import socket
import tempfile
import threading
import urllib.error
import urllib.request

from scroll_annotator import sample, server, settings, shelf

SHAPE = (96, 256, 256)
_made = {}


def small_scroll():
    """A folder with both volumes of a small made-up scroll, made once for all tests of a run."""
    if "at" not in _made:
        _made["at"] = tempfile.mkdtemp(prefix="scroll-annotator-sample-")
        sample.make(_made["at"], SHAPE)
        import atexit

        atexit.register(shutil.rmtree, _made["at"], True)
    return _made["at"]


class App:
    """The running app. `ask` and `send` speak to it as a page does."""

    def __init__(self, data, port=0, **given):
        with socket.socket() as s:
            if os.name != "nt":
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # as the app does: a port just left can be taken again
            s.bind(("127.0.0.1", port))
            self.port = s.getsockname()[1]
        self.data = data
        self.books = shelf.Shelf(settings.data_folder(data))
        self.app = server.make(settings.load(data, port=self.port, **given), self.books)
        self.at = f"http://{given.get('address', '127.0.0.1')}:{self.port}/"
        threading.Thread(target=self.app.serve_forever, args=(0.05,), daemon=True).start()

    def stop(self):
        self.app.shutdown()
        self.app.server_close()

    def ask(self, path, body=None, **headers):
        """The answer's code and its bytes."""
        h = {"Origin": self.at[:-1], "Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
        try:
            with urllib.request.urlopen(
                urllib.request.Request(self.at + path, None if body is None else json.dumps(body).encode(), h)
            ) as a:
                return a.status, a.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def json(self, path, body=None):
        c, b = self.ask(path, body)
        assert c == 200, (path, c, b[:300])
        return json.loads(b)


@contextlib.contextmanager
def from_outside(a, address="10.0.0.9"):
    """As long as it lasts, every connection counts as one from another device. No door is opened for it."""
    take = a.app.finish_request
    a.app.finish_request = lambda request, _: take(request, (address, 50000))
    try:
        yield
    finally:
        a.app.finish_request = take


@contextlib.contextmanager
def running(**given):
    """The app with the small made-up scroll on its shelf: the app, and the scan's name."""
    data = tempfile.mkdtemp(prefix="scroll-annotator-test-")
    a = App(data, **given)
    try:
        yield a, a.books.add(small_scroll() + "/" + sample.SCAN, "Made up")["id"]
    finally:
        a.stop()
        shutil.rmtree(data, True)


def marks_file(a, scan):
    return os.path.join(a.data, "marks", scan, "marks.jsonl")
