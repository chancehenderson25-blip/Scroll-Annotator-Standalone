# Settings

`settings.json` in [the data folder](data-folder.md) is the one place for them. It is written at the first start with the usual values. Change it with any text
editor while the app isn't running: it is read once, at the start. If something in it can't be right, the app says what and doesn't start. Delete the
file to get the usual values back.

| | Usual | |
|---|---|---|
| `address` | `"127.0.0.1"` | Which address to listen on. This one is your computer only. **Read [other-devices.md](other-devices.md) before you change it** |
| `port` | `8642` | The number after the colon in the page's address |
| `names` | `[]` | The names or numbers by which other devices reach this computer. Only requests to one of them are answered |
| `memory_mb` | `1000` | Unpacked scan to keep in memory, in megabytes; at least 50 |
| `open_browser` | `true` | Open the page at the start |
| `brush_sizes` | five widths | What is listed beside the brush: name and micrometers. 0 is one voxel |
| `width_names` | | What a width is called for each kind of structure: "up to so many micrometers, name". `null` means any width above |

The widths come from what is commonly given for papyrus: a sheet of 100 to 200 micrometers, each of its two plies 50 to 100. If your scroll is
different, put your own there:

```json
"brush_sizes": [["One voxel", 0], ["Ply", 60], ["Wrap", 130]],
"width_names": {"wrap": [[90, "Thin wrap"], [null, "Thick wrap"]]}
```

If you give `width_names`, give all kinds you use: for those you leave out the page only says "Region width".

## At the start

These count for one start only and go before the file:

| | |
|---|---|
| a folder or an address | Put this scan on the shelf and open it |
| `--sample` | Make the made-up scroll, if it isn't there yet, and open it |
| `--data FOLDER` | Another data folder |
| `--port`, `--address`, `--memory` | As in the file |
| `--name` | As `names`; may be given more than once |
| `--no-browser` | Don't open the page |
| `--version`, `--help` | |

**"Port 8642 can't be used"** means that something listens there already, most often the app itself in another window. Look there, or give another `--port`.

## What the browser keeps

Where you left off in each scan, the size of the brush, the switch for pen pressure, where windows stand, and strokes that couldn't be saved yet. The
last wait there until the app answers again, so don't clear the browser's data while the page says NOT SAVED.
