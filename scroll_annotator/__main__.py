"""Starts the app:  python -m scroll_annotator [a scan to open] [--data FOLDER]"""

import argparse
import os
import shutil
import subprocess
import sys
import threading
import webbrowser

from . import __version__, server, settings, shelf


def main(args=None):
    p = argparse.ArgumentParser(
        prog="scroll-annotator", description="Draw wraps, plies and gaps on scans of rolled papyri, in the browser."
    )
    p.add_argument("scan", nargs="?", help="a scan to put on the shelf and open: an OME-Zarr volume (a folder or an http(s) address) or a folder of TIFF slices")
    p.add_argument(
        "--data",
        help="the folder for settings, shelf and marks (else the variable SCROLL_ANNOTATOR_DATA, else scroll-annotator in your home folder)",
    )
    p.add_argument("--port", type=int, help="the port to listen on (8642)")
    p.add_argument(
        "--address",
        help="the address to listen on. The usual 127.0.0.1 is this computer only; 0.0.0.0 lets other devices in, WITHOUT A PASSWORD",
    )
    p.add_argument(
        "--name",
        action="append",
        dest="names",
        help="a name or number other devices use for this computer; may be given more than once",
    )
    p.add_argument("--memory", type=int, dest="memory_mb", help="megabytes of unpacked scan to keep in memory (1000)")
    p.add_argument("--sample", action="store_true", help="make the made-up scroll, if it isn't there yet, and open it")
    p.add_argument("--no-browser", action="store_true", help="don't open the page by itself")
    p.add_argument("--version", action="version", version=__version__)
    a = p.parse_args(args)
    if sys.stdout:
        sys.stdout.reconfigure(line_buffering=True)
    folder = settings.data_folder(a.data)
    try:
        s = settings.load(
            folder,
            address=a.address,
            port=a.port,
            names=a.names,
            memory_mb=a.memory_mb,
            open_browser=False if a.no_browser else None,
        )
        books = shelf.Shelf(folder)
        first = None
        if a.sample:
            print("Making the made-up scroll" if not books.sample_there() else "The made-up scroll is there already")
            first = books.sample()
        if a.scan:
            first = books.add(a.scan)["id"]
        app = server.make(s, books)
    except shelf.NeedsSize as e:
        sys.exit(f"{e} Start without it and add it on the page, which asks for the size.")
    except (settings.Wrong, shelf.CantOpen, OSError) as e:
        sys.exit(f"It can't start: {e}")
    page = f"http://{'127.0.0.1' if s['address'] in ('0.0.0.0', '::') else s['address']}:{s['port']}/"
    print(f"Open {page}")
    print(f"Marks, shelf and settings are in {folder}")
    if settings.this_computer_only(s):
        print("Only this computer can open the page")
    else:
        print(
            f"OTHER DEVICES CAN OPEN THIS PAGE, WITHOUT A PASSWORD, by: {', '.join(sorted(app.names - {'127.0.0.1', 'localhost', '[::1]'})) or 'no name yet, give one with --name'}"
        )
    print("Ctrl+C stops it")
    if s["open_browser"]:
        threading.Timer(0.5, _open_app_window, [page + (f"#scan={first}" if first else "")]).start()
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Every finished stroke was saved when it was made")


def _open_app_window(url):
    """Open Scroll-Annotator in a clean standalone app window (Chrome/Edge --app=), falling back to default browser."""
    candidates = []
    if sys.platform == "win32":
        for root in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""), os.environ.get("LOCALAPPDATA", "")):
            if not root:
                continue
            candidates.extend([
                os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(root, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
            ])
    else:
        for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
            found = shutil.which(name)
            if found:
                candidates.append(found)
    for exe in candidates:
        if exe and os.path.isfile(exe):
            try:
                subprocess.Popen([exe, f"--app={url}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except OSError:
                continue
    webbrowser.open(url)


if __name__ == "__main__":
    main()
