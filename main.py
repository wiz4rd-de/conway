"""Conway's Game of Life — pygame edition.

Run with:  uv run main.py

Controls
--------
Mouse:    left-drag draws cells, right-drag erases, middle-drag pans,
          wheel zooms (anchored at the cursor)
Keyboard: Space start/stop, N single step, C color panel,
          +/- speed, arrows pan
"""

from __future__ import annotations

import math
import sys
from collections import Counter

import pygame

NEIGHBORS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))

ZOOM_LEVELS = (4, 6, 8, 12, 16, 24, 32, 48, 64)  # cell size in pixels
SPEED_LEVELS = (1, 2, 4, 8, 15, 30, 60)  # generations per second

DEFAULT_COLORS = {
    "born": [70, 200, 185],     # teal
    "alive": [205, 205, 210],   # light gray
    "dying": [235, 145, 60],    # orange
    "background": [24, 26, 31],
}
COLOR_LABELS = {
    "born": "New born",
    "alive": "Living",
    "dying": "Dying",
    "background": "Background",
}
CHANNELS = (("R", (210, 90, 90)), ("G", (90, 190, 90)), ("B", (100, 130, 230)))

TOOLBAR_H = 44
PANEL_W = 280


def step(live: set[tuple[int, int]]) -> set[tuple[int, int]]:
    """Compute the next generation of a sparse set of live cells."""
    counts: Counter = Counter()
    for x, y in live:
        for dx, dy in NEIGHBORS:
            counts[(x + dx, y + dy)] += 1
    return {c for c, n in counts.items() if n == 3 or (n == 2 and c in live)}


def lighten(color, f):
    return tuple(min(255, int(c + (255 - c) * f)) for c in color)


def darken(color, f):
    return tuple(int(c * f) for c in color)


class Button:
    def __init__(self, label, callback):
        self.label = label  # str or callable returning str
        self.callback = callback
        self.rect = pygame.Rect(0, 0, 0, 0)

    def text(self):
        return self.label() if callable(self.label) else self.label


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1100, 750), pygame.RESIZABLE)
        pygame.display.set_caption("Conway's Game of Life")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 22)
        self.small = pygame.font.SysFont(None, 18)

        self.colors = {k: list(v) for k, v in DEFAULT_COLORS.items()}
        self.live: set[tuple[int, int]] = set()
        self.born: set[tuple[int, int]] = set()
        self.next_gen: set[tuple[int, int]] = set()
        self.dirty = False  # live set edited; next_gen needs recompute
        self.generation = 0
        self.running_sim = False
        self.speed_i = 3
        self.zoom_i = 4
        self.acc = 0.0

        w, h = self.screen.get_size()
        self.offx = w / 2  # screen position of world origin
        self.offy = h / 2

        self.panel_open = False
        self.panel_rect = pygame.Rect(0, 0, 0, 0)
        self.slider_rects: list[tuple[pygame.Rect, str, int]] = []
        self.reset_rect = pygame.Rect(0, 0, 0, 0)
        self.active_slider: tuple[str, int] | None = None

        self.painting: str | None = None  # "draw" / "erase"
        self.last_cell: tuple[int, int] | None = None
        self.panning = False
        self.pan_anchor = (0, 0, 0.0, 0.0)

        self.buttons = [
            Button(lambda: "Stop" if self.running_sim else "Start", self.toggle_run),
            Button("Step", self.single_step),
            Button("Speed -", lambda: self.change_speed(-1)),
            Button("Speed +", lambda: self.change_speed(+1)),
            Button("Zoom -", lambda: self.change_zoom(-1)),
            Button("Zoom +", lambda: self.change_zoom(+1)),
            Button("Clear", self.clear),
            Button("Colors", self.toggle_panel),
        ]

    # ------------------------------------------------------------- controls

    @property
    def cell_size(self):
        return ZOOM_LEVELS[self.zoom_i]

    def toggle_run(self):
        self.running_sim = not self.running_sim
        self.acc = 0.0

    def toggle_panel(self):
        self.panel_open = not self.panel_open
        self.active_slider = None

    def change_speed(self, d):
        self.speed_i = max(0, min(len(SPEED_LEVELS) - 1, self.speed_i + d))

    def change_zoom(self, d, anchor=None):
        new_i = max(0, min(len(ZOOM_LEVELS) - 1, self.zoom_i + d))
        if new_i == self.zoom_i:
            return
        w, h = self.screen.get_size()
        ax, ay = anchor if anchor else (w / 2, h / 2)
        old, new = ZOOM_LEVELS[self.zoom_i], ZOOM_LEVELS[new_i]
        # keep the world point under the anchor fixed on screen
        self.offx = ax - (ax - self.offx) * new / old
        self.offy = ay - (ay - self.offy) * new / old
        self.zoom_i = new_i

    def clear(self):
        self.live.clear()
        self.born.clear()
        self.next_gen.clear()
        self.generation = 0
        self.dirty = False

    def single_step(self):
        self.running_sim = False
        self.step_generation()

    def step_generation(self):
        old = self.live
        self.live = step(old) if self.dirty else self.next_gen
        self.born = self.live - old
        self.next_gen = step(self.live)
        self.dirty = False
        self.generation += 1

    # ----------------------------------------------------------- conversion

    def cell_at(self, pos):
        return (
            math.floor((pos[0] - self.offx) / self.cell_size),
            math.floor((pos[1] - self.offy) / self.cell_size),
        )

    def paint_cell(self, cell):
        if self.painting == "erase":
            self.live.discard(cell)
            self.born.discard(cell)
        else:
            self.live.add(cell)
            self.born.add(cell)
        self.dirty = True

    def paint_line(self, a, b):
        """Paint every cell on the segment a..b so fast drags leave no gaps."""
        steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
        for i in range(steps + 1):
            t = i / steps
            self.paint_cell((round(a[0] + (b[0] - a[0]) * t),
                             round(a[1] + (b[1] - a[1]) * t)))

    # --------------------------------------------------------------- events

    def handle_event(self, ev):
        if ev.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif ev.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode(ev.size, pygame.RESIZABLE)
        elif ev.type == pygame.KEYDOWN:
            self.handle_key(ev.key)
        elif ev.type == pygame.MOUSEWHEEL:
            self.change_zoom(1 if ev.y > 0 else -1, pygame.mouse.get_pos())
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            self.handle_mouse_down(ev)
        elif ev.type == pygame.MOUSEBUTTONUP:
            if ev.button in (1, 3):
                self.painting = None
                self.last_cell = None
                self.active_slider = None
            elif ev.button == 2:
                self.panning = False
        elif ev.type == pygame.MOUSEMOTION:
            self.handle_mouse_motion(ev)

    def handle_key(self, key):
        if key == pygame.K_SPACE:
            self.toggle_run()
        elif key == pygame.K_n:
            self.single_step()
        elif key == pygame.K_c:
            self.toggle_panel()
        elif key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
            self.change_speed(+1)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.change_speed(-1)
        elif key == pygame.K_LEFT:
            self.offx += self.cell_size * 4
        elif key == pygame.K_RIGHT:
            self.offx -= self.cell_size * 4
        elif key == pygame.K_UP:
            self.offy += self.cell_size * 4
        elif key == pygame.K_DOWN:
            self.offy -= self.cell_size * 4

    def handle_mouse_down(self, ev):
        pos = ev.pos
        if ev.button == 1:
            for b in self.buttons:
                if b.rect.collidepoint(pos):
                    b.callback()
                    return
            if self.panel_open and self.panel_rect.collidepoint(pos):
                self.handle_panel_click(pos)
                return
        if self.panel_open and self.panel_rect.collidepoint(pos):
            return
        if pos[1] <= TOOLBAR_H:
            return
        if ev.button in (1, 3):
            self.painting = "draw" if ev.button == 1 else "erase"
            cell = self.cell_at(pos)
            self.paint_cell(cell)
            self.last_cell = cell
        elif ev.button == 2:
            self.panning = True
            self.pan_anchor = (pos[0], pos[1], self.offx, self.offy)

    def handle_mouse_motion(self, ev):
        if self.panning:
            ax, ay, ox, oy = self.pan_anchor
            self.offx = ox + ev.pos[0] - ax
            self.offy = oy + ev.pos[1] - ay
        elif self.active_slider:
            self.drag_slider(ev.pos)
        elif self.painting:
            if self.panel_open and self.panel_rect.collidepoint(ev.pos):
                return
            if ev.pos[1] <= TOOLBAR_H:
                return
            cell = self.cell_at(ev.pos)
            if cell != self.last_cell:
                self.paint_line(self.last_cell or cell, cell)
                self.last_cell = cell

    def handle_panel_click(self, pos):
        if self.reset_rect.collidepoint(pos):
            self.colors = {k: list(v) for k, v in DEFAULT_COLORS.items()}
            return
        for rect, key, ch in self.slider_rects:
            if rect.inflate(12, 10).collidepoint(pos):
                self.active_slider = (key, ch)
                self.drag_slider(pos)
                return

    def drag_slider(self, pos):
        key, ch = self.active_slider
        for rect, k, c in self.slider_rects:
            if k == key and c == ch:
                t = (pos[0] - rect.x) / max(1, rect.width)
                self.colors[key][ch] = max(0, min(255, round(t * 255)))
                return

    # --------------------------------------------------------------- update

    def update(self, dt):
        if self.dirty:
            self.next_gen = step(self.live)
            self.dirty = False
        if not self.running_sim:
            return
        self.acc += dt
        interval = 1.0 / SPEED_LEVELS[self.speed_i]
        steps = 0
        while self.acc >= interval and steps < 10:
            self.acc -= interval
            self.step_generation()
            steps += 1
        if self.acc >= interval:  # can't keep up; drop the backlog
            self.acc = 0.0

    # ----------------------------------------------------------------- draw

    def draw(self):
        w, h = self.screen.get_size()
        self.screen.fill(self.colors["background"])
        self.draw_grid(w, h)
        self.draw_cells(w, h)
        self.draw_toolbar(w)
        if self.panel_open:
            self.draw_panel(w, h)
        if not self.live and not self.running_sim:
            hint = self.font.render(
                "Paint cells with the mouse: left = draw, right = erase, "
                "middle-drag = pan, wheel = zoom",
                True, lighten(self.colors["background"], 0.45))
            self.screen.blit(hint, hint.get_rect(center=(w // 2, h // 2 + 60)))
        pygame.display.flip()

    def draw_grid(self, w, h):
        size = self.cell_size
        if size < 8:
            return
        color = lighten(self.colors["background"], 0.07)
        x = math.floor(self.offx) % size
        while x < w:
            pygame.draw.line(self.screen, color, (x, TOOLBAR_H), (x, h))
            x += size
        y = math.floor(self.offy) % size
        while y < h:
            if y > TOOLBAR_H:
                pygame.draw.line(self.screen, color, (0, y), (w, y))
            y += size

    def cell_color(self, cell, dying):
        if cell in self.born:
            return self.colors["born"]
        if cell in dying:
            return self.colors["dying"]
        return self.colors["alive"]

    def draw_cells(self, w, h):
        size = self.cell_size
        ox, oy = math.floor(self.offx), math.floor(self.offy)
        x0 = math.floor(-self.offx / size) - 1
        x1 = math.floor((w - self.offx) / size) + 1
        y0 = math.floor(-self.offy / size) - 1
        y1 = math.floor((h - self.offy) / size) + 1
        dying = self.live - self.next_gen
        bevel = max(1, size // 5)
        for cell in self.live:
            cx, cy = cell
            if not (x0 <= cx <= x1 and y0 <= cy <= y1):
                continue
            rect = pygame.Rect(ox + cx * size, oy + cy * size, size, size)
            base = self.cell_color(cell, dying)
            pygame.draw.rect(self.screen, base, rect)
            # bevel only on edges facing dead cells, so a connected group
            # of cells reads as a single extruded object
            if (cx, cy - 1) not in self.live:
                pygame.draw.rect(self.screen, lighten(base, 0.45),
                                 (rect.x, rect.y, size, bevel))
            if (cx - 1, cy) not in self.live:
                pygame.draw.rect(self.screen, lighten(base, 0.30),
                                 (rect.x, rect.y, bevel, size))
            if (cx, cy + 1) not in self.live:
                pygame.draw.rect(self.screen, darken(base, 0.55),
                                 (rect.x, rect.bottom - bevel, size, bevel))
            if (cx + 1, cy) not in self.live:
                pygame.draw.rect(self.screen, darken(base, 0.70),
                                 (rect.right - bevel, rect.y, bevel, size))

    def draw_toolbar(self, w):
        pygame.draw.rect(self.screen, (40, 42, 50), (0, 0, w, TOOLBAR_H))
        pygame.draw.line(self.screen, (60, 63, 74), (0, TOOLBAR_H), (w, TOOLBAR_H))
        mouse = pygame.mouse.get_pos()
        x = 8
        for b in self.buttons:
            text = b.text()
            tw = self.font.size(text)[0]
            b.rect = pygame.Rect(x, 7, tw + 22, TOOLBAR_H - 14)
            hover = b.rect.collidepoint(mouse)
            pygame.draw.rect(self.screen, (78, 82, 96) if hover else (58, 61, 72),
                             b.rect, border_radius=6)
            label = self.font.render(text, True, (230, 230, 235))
            self.screen.blit(label, label.get_rect(center=b.rect.center))
            x = b.rect.right + 6
        status = (f"Gen {self.generation}   Pop {len(self.live)}   "
                  f"{SPEED_LEVELS[self.speed_i]} gen/s   {self.cell_size} px")
        label = self.small.render(status, True, (180, 183, 192))
        self.screen.blit(label, label.get_rect(
            midright=(w - 10, TOOLBAR_H // 2)))

    def draw_panel(self, w, h):
        keys = list(self.colors.keys())
        block_h = 22 + len(CHANNELS) * 24 + 10
        panel_h = 40 + len(keys) * block_h + 44
        self.panel_rect = pygame.Rect(w - PANEL_W - 8, TOOLBAR_H + 8,
                                      PANEL_W, panel_h)
        p = self.panel_rect
        pygame.draw.rect(self.screen, (38, 40, 48), p, border_radius=8)
        pygame.draw.rect(self.screen, (70, 74, 86), p, 1, border_radius=8)
        title = self.font.render("Colors", True, (230, 230, 235))
        self.screen.blit(title, (p.x + 12, p.y + 10))

        self.slider_rects = []
        y = p.y + 40
        for key in keys:
            label = self.small.render(COLOR_LABELS[key], True, (210, 212, 220))
            self.screen.blit(label, (p.x + 12, y + 2))
            swatch = pygame.Rect(p.right - 40, y, 28, 16)
            pygame.draw.rect(self.screen, self.colors[key], swatch,
                             border_radius=3)
            pygame.draw.rect(self.screen, (90, 94, 108), swatch, 1,
                             border_radius=3)
            y += 22
            for ch, (name, ch_color) in enumerate(CHANNELS):
                track = pygame.Rect(p.x + 30, y + 7, PANEL_W - 30 - 56, 6)
                self.slider_rects.append((track, key, ch))
                cl = self.small.render(name, True, ch_color)
                self.screen.blit(cl, (p.x + 12, y + 2))
                pygame.draw.rect(self.screen, (62, 65, 76), track,
                                 border_radius=3)
                val = self.colors[key][ch]
                fill = track.copy()
                fill.width = round(track.width * val / 255)
                pygame.draw.rect(self.screen, ch_color, fill, border_radius=3)
                hx = track.x + round(track.width * val / 255)
                pygame.draw.circle(self.screen, (225, 227, 233),
                                   (hx, track.centery), 6)
                vl = self.small.render(str(val), True, (190, 193, 202))
                self.screen.blit(vl, (track.right + 8, y + 2))
                y += 24
            y += 10

        self.reset_rect = pygame.Rect(p.x + 12, y + 4, p.width - 24, 28)
        hover = self.reset_rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (78, 82, 96) if hover else (58, 61, 72),
                         self.reset_rect, border_radius=6)
        label = self.small.render("Reset to defaults", True, (225, 227, 233))
        self.screen.blit(label, label.get_rect(center=self.reset_rect.center))

    # ------------------------------------------------------------------ run

    def run(self, max_frames=None):
        frames = 0
        while max_frames is None or frames < max_frames:
            dt = self.clock.tick(60) / 1000.0
            for ev in pygame.event.get():
                self.handle_event(ev)
            self.update(dt)
            self.draw()
            frames += 1
        pygame.quit()


def main():
    Game().run()


if __name__ == "__main__":
    main()
