# The page on another device

As it comes, only the computer that runs the app can open the page. That is the safe way, and there are two others.

## From another computer: through ssh

If you can log in by ssh to the computer that runs the app, leave the app as it is and give this on the computer you sit at:

    ssh -L 8642:127.0.0.1:8642 you@that-computer

Then open http://127.0.0.1:8642/ there. ssh asks who you are and hides what goes over the network, and nobody else gets in. Start the app itself with
`--no-browser`.

## From a tablet or phone: open the app to the network

    .venv/bin/python -m scroll_annotator --address 0.0.0.0 --name 192.168.1.20

(on Windows `.venv\Scripts\python -m ...`), with your computer's own number in place of 192.168.1.20: `ipconfig` tells it on Windows, `hostname -I` on
Linux. On the tablet open `http://192.168.1.20:8642/`. Your computer's firewall may ask whether to let the app through, or has to be told.

**What that opens:**

- **There is no password.** Whoever reaches this computer on the network and knows the address can work with what is on the shelf as you can: see
  the scans, paint, erase, remove. A stroke somebody erased can still be got out of the marks file, but not with a button.
- **They can't point the app at anything new.** Adding a scan, saying where one lies now, and bringing in a file take a path or an address, and the app
  takes those only from this computer itself: from a page opened here at `http://127.0.0.1:8642/`, or through ssh as above. By the number you gave with
  `--name`, this computer counts as another device too.
- **They aren't told where things lie.** Of a scan they see the last name of its folder or address, of a saved file the way from `exports` on.
- **They can fill the disk** with saved files, and write over files in `exports`.
- **A program on this computer that passes on what others ask,** such as a web server set before the app, makes them all look like this computer itself. Then
  neither of the two holds.
- **Nothing is encrypted.** Others on the same network may be able to read along.

So do it only on a network where you trust everybody, never on a public one and never through your router to the internet, and stop the app when you are done. The
page says, above the list and in the help, that it is open to others as long as it is.

**What stands in the way of others:** the app answers only to the names given with `--name` and to this computer's own (127.0.0.1, localhost), and takes
changes only from its own page. This keeps other web sites from using your browser to get at it. It doesn't keep people out.

`address` and `names` can stand in [settings.json](settings.md) for good. Better give them at the start, so that the app isn't open when you have forgotten it.
