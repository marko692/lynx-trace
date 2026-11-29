# Grasshopper reader: wiring guide

The reader turns a LYNX TRACE result (`result.json`) into Rhino geometry in Grasshopper: slab outlines, façade rectangles, façade panels of a chosen width, column axes, a north arrow and an information list, and, per façade plane of the open façade, one surface with its storey lines and column axes, and panels on one grid across the storeys.

> **Untested inside Rhino.** The component script `grasshopper/lynxtrace_reader.py` was written without access to Rhino and has never run inside Grasshopper. Its logic lives in `grasshopper/core.py`, which is unit-tested outside Rhino. A person must carry out the checklist at the end of this page before anyone relies on the component.

If you only want to look at a result in Rhino, without Grasshopper, use the `.3dm` export instead:

```
python tools/export_3dm.py results/synthetic/S2.json S2.3dm --module 1.5
```

Open `S2.3dm` in Rhino. The layers are Outlines, Facades, Panels 1.5 m, Columns, North, Info, Facade planes (plane outlines), Plane lines (storey lines and column axes) and Plane panels 1.5 m.

## What you need

**If you received the files as a zip, extract (unzip) the whole folder first. Do not open files directly from inside a zip preview, or the component will not find `core.py`.**

- Rhino 8 (the Script component with Python 3 exists from Rhino 8 onwards). When starting Rhino, pick a **Meters** template (e.g. *Large Objects - Meters*) because LYNX TRACE coordinates are in metres.
- The `lynx-trace` folder, including `grasshopper/core.py` and `grasshopper/lynxtrace_reader.py`.
- A result file, for example `S2.json` (or `results/synthetic/S2.json`).

## Wiring, step by step

1. Start Rhino 8 with a **Meters** template. Click in Rhino's top `Command:` box, type `Grasshopper`, and press Enter. The Grasshopper window opens.
2. **Save first.** In Grasshopper choose File > Save Document As and save the empty definition as `lynxtrace.gh` **inside the `lynx-trace/grasshopper` folder**, next to `core.py`. The component finds `core.py` in the folder of the saved definition. (Alternative: set the Windows environment variable `LYNXTRACE_GH` to that folder and restart Rhino.)
3. Add the Script component: double-click on the empty canvas, type `Python 3 Script` (or `Script`), and pick the **Python 3 Script** component. Double-click the component to open the editor.
4. In the editor, delete what is there. In File Explorer, **right-click** `grasshopper/lynxtrace_reader.py` → **Open with** → **Notepad** (do not double-click a `.py` file). Copy all of it, paste it into the script editor, press **Run / F5** (or click the green play button) to save, and close the editor.
5. Set the **inputs**. Zoom into the component until small ⊕ and ⊖ signs appear on its left edge. Use them until there are five inputs. Right-click each input, click its name and rename it, in this order: `json_text`, `path`, `module`, `storey`, `reload`. Then right-click each input again and set the type hint: `json_text` str, `path` str, `module` float, `storey` int, `reload` bool. All five use Item Access (the default).
6. Set the **outputs** the same way on the right edge (leaving `out` if shown, or removing it): nine outputs named `outlines`, `facades`, `panels`, `columns`, `north`, `info`, `planes`, `plane_lines`, `plane_panels`. The first six are per storey and per segment; the last three are per façade plane.
7. Connect the inputs (drag from a component's right semicircle to the Script component's left semicircle):
   - `path`: add a **Panel** (double-click the canvas, type `Panel`), double-click inside the Panel, type or paste the full path of the result file (for example `C:\Users\you\lynx-trace\S2.json`), click outside to finish, and connect it to `path`.
   - `json_text`: leave it unconnected (use it only when the JSON text itself comes from another component).
   - `module`: add a **Number Slider**, set it from 0.5 to 3.0 (right-click > Edit), value 1.5, and connect it.
   - `storey`: add a Number Slider, right-click > Edit > set Rounding to **N (Integer)**, range 0 to 10, value 0, and connect it. 0 shows all storeys. 1 to N shows that storey, counted from the lowest: `storey` = 3 shows the third storey.
   - `reload`: add a **Button** and connect it.
8. Connect the outputs to see them: add a **Panel** to `info` to read the summary. The geometry outputs preview in the Rhino viewport automatically — if you do not see the building, click in the Rhino Perspective viewport, type `ZE` (Zoom Extents), and press Enter.

## How a changed file is re-read

The component reads the JSON file again every time it runs. Three things make it run:

1. **Any input changes**, for example the module slider or pressing the `reload` Button. Pressing the Button is the simple, reliable way to re-read the file after you have produced a new result.
2. **The file changes on disk.** When `path` is used, the component starts a Grasshopper file watcher on that file (`GH_FileWatcher.CreateFileWatcher` with the event `Changed`, from the Grasshopper SDK on developer.rhino3d.com). When the file changes, the watcher calls back, and the component expires itself on Rhino's user-interface thread (`RhinoApp.InvokeOnUiThread`, then `ExpireSolution(True)`, which in the SDK's words means "the solution will be recomputed straight away"). This is the documented mechanism; it is untested here.
3. Opening the definition or pressing F5 (recompute).

If automatic re-reading does not work in your Rhino version, use the `reload` Button.

The McNeel help page for the built-in File Path parameter could not be retrieved while this guide was written (HTTP 403 and "Access Denied"), so this guide does not describe that parameter's options.

## Changing the module

Move the `module` slider. The `panels` and `plane_panels` outputs are rebuilt at once. `panels` divides each façade segment into panels of that width from its start point; the last panel of a segment takes the remainder (a remainder under 1 mm is dropped). `plane_panels` uses one grid per façade plane, starting at the plane's first point, so joints line up across storeys; a set-back storey starts with a part panel.

## Checklist for S2 (what you should see)

Use `results/synthetic/S2.json`, `module` = 1.5, `storey` = 0 (all storeys).

- [ ] The `info` panel starts with `file: S2.ifc (IFC4)` and lists 4 storeys, height `13.2 m [high]`.
- [ ] `outlines`: 4 closed rectangles, 24 m by 12 m, at heights 0, 3.3, 6.6 and 9.9 m. The first corner of each is at (0, 0).
- [ ] `facades`: 16 vertical rectangles, 4 per storey, each 3.3 m high.
- [ ] `panels`: 192 rectangles (per storey 16 on each long side and 8 on each short side). Move `module` to 2.0: 144 panels (12 + 6 per pair of sides per storey).
- [ ] `columns`: 36 vertical lines, 3.3 m long, at x = 6, 12, 18 and y = 0.3, 6.0, 11.7 on every storey.
- [ ] `north`: one line from the centre of the ground-floor outline pointing along +Y (true north is the project Y axis in S2).
- [ ] `planes`: 4 vertical surfaces, 24 m or 12 m long and 13.2 m high. `plane_lines`: 22 lines (4 storey lines on each plane, and 3 column axes on each long plane). `plane_panels`: 192 panels at 1.5 m.
- [ ] With `results/synthetic/S4_setback.json`: 5 plane surfaces; on the south plane the two top storeys' panels start at x = 4 m and then follow the joints of the storeys below.
- [ ] Set `storey` to 3 (the third storey): one outline at 6.6 m, 4 façade rectangles, 9 columns. Set it back to 0: all four storeys return.
- [ ] With `results/synthetic/S2_north30.json` the north line turns 30 degrees anticlockwise.
- [ ] Re-export S2 (`lynxtrace extract benchmark/synthetic/S2.ifc --out results/synthetic/S2.json --deterministic`) while Grasshopper is open: the geometry recomputes by itself (file watcher) or after pressing `reload`.
- [ ] Record the Rhino version, and any error message the component shows (right-click the component > Errors), in `docs/usability-test.md` or in an issue note.
