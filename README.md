# Conway's Game of Life

Conway's Game of Life in Python + pygame, on an infinite, pannable, zoomable
grid.

![screenshot](screenshot.png)

## Run

Requires [uv](https://docs.astral.sh/uv/):

```sh
uv run main.py
```

## How to use

Paint an initial pattern with the mouse, then press **Start**.

| Input | Action |
| --- | --- |
| Left mouse drag | Draw cells |
| Right mouse drag | Erase cells |
| Middle mouse drag | Pan |
| Mouse wheel | Zoom (anchored at cursor) |
| `Space` | Start / stop |
| `N` | Single step |
| `C` | Toggle color panel |
| `+` / `-` | Speed up / down |
| Arrow keys | Pan |

The toolbar has **Start/Stop**, **Step**, **Speed -/+**, **Zoom -/+**,
**Clear** and **Colors** buttons. The window is resizable.

## Eye candy

* Cells are beveled for a pseudo-3D look; the bevel is only drawn on edges
  facing dead cells, so connected cells are shaded as one extruded object.
* New born cells are teal, living cells light gray, and cells that will die
  next generation are orange.
* All colors (including the background) are configurable in-game via the
  **Colors** panel.
