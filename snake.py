"""
Snake Game — Modern Edition
============================================================
A polished, professional Snake game built entirely with Python's
standard library (Tkinter). No external / third-party packages needed.

Features
--------
- Clean Object-Oriented design (Snake, Food, HighScoreManager, SnakeGameApp)
- Modern, light-themed UI
- Start menu with difficulty selection (Easy / Medium / Hard)
- Live score + persistent high score (saved to a local JSON file next to
  this script, so it survives between runs)
- Smooth, interpolated animation between grid steps (the snake glides
  instead of jumping cell-to-cell)
- Pause / Resume (press P, or use the on-screen button)
- Restart at any time (press R, or use the on-screen button)
- Dedicated Game Over screen with final score / high score
- Keyboard controls: Arrow keys AND WASD
- Progressive difficulty: the snake speeds up as it eats more food
- Responsive layout: the play-field rescales smoothly when the window
  is resized, the UI panels stretch to fill the available space

How to run
----------
    python snake.py

Just open this single file in PyCharm (or any Python 3.8+ interpreter)
and hit Run — there is nothing else to install.
"""

import tkinter as tk
from tkinter import font as tkfont
import json
import os
import random
import time


# ============================================================================
# Configuration & Constants
# ============================================================================

class Config:
    """Central place for every tunable constant and the color palette.

    Keeping all of this in one class makes it trivial to re-theme the
    game or tweak its difficulty balance without hunting through the
    rest of the code.
    """

    # The game logic works on a fixed logical grid (columns x rows).
    # The *pixel* size of each cell is recomputed whenever the window is
    # resized -- this is what makes the layout responsive while keeping
    # all of the collision / movement logic independent of screen size.
    GRID_COLS = 25
    GRID_ROWS = 25
    MIN_CELL_SIZE = 14

    WINDOW_MIN_WIDTH = 720
    WINDOW_MIN_HEIGHT = 780

    # --- Light theme palette ------------------------------------------------
    BG_COLOR = "#F4F7FB"          # app background
    PANEL_COLOR = "#FFFFFF"       # cards / panels / play field background
    BORDER_COLOR = "#E1E8F0"      # subtle borders & grid lines
    TEXT_PRIMARY = "#2C3E50"      # main text color
    TEXT_SECONDARY = "#7F8C9B"    # muted / secondary text
    ACCENT = "#4A90D9"            # primary accent (buttons, highlights)
    ACCENT_DARK = "#3673B5"       # accent hover / pressed state
    SNAKE_BODY = "#66BB6A"
    SNAKE_BODY_ALT = "#81C784"
    SNAKE_HEAD = "#2E7D32"
    FOOD_COLOR = "#EF5350"
    FOOD_GLOW = "#FFCDD2"
    OVERLAY_TEXT = "#FFFFFF"

    FONT_FAMILY = "Segoe UI"

    # --- Difficulty presets ---------------------------------------------------
    # start_delay : ms between logic ticks when a new game begins
    # min_delay   : fastest the snake is ever allowed to move (a speed cap)
    # step        : how many ms the delay shrinks by every time food is eaten
    DIFFICULTIES = {
        "Easy":   {"start_delay": 150, "min_delay": 95, "step": 2, "icon": "🐢"},
        "Medium": {"start_delay": 115, "min_delay": 65, "step": 3, "icon": "🐇"},
        "Hard":   {"start_delay": 85,  "min_delay": 45, "step": 4, "icon": "🔥"},
    }

    # High score is stored as JSON right next to this script.
    HIGH_SCORE_FILE = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "snake_highscore.json"
    )


# ============================================================================
# Persistence
# ============================================================================

class HighScoreManager:
    """Loads and saves the high score to a small local JSON file."""

    def __init__(self, filepath):
        self.filepath = filepath

    def load(self):
        """Return the saved high score, or 0 if none exists / file is bad."""
        try:
            with open(self.filepath, "r") as f:
                data = json.load(f)
                return int(data.get("high_score", 0))
        except (FileNotFoundError, json.JSONDecodeError, ValueError, OSError):
            return 0

    def save(self, score):
        """Persist a new high score. Fails silently -- never crash a game
        over a disk write error."""
        try:
            with open(self.filepath, "w") as f:
                json.dump({"high_score": score}, f)
        except OSError:
            pass


# ============================================================================
# Game entities
# ============================================================================

class Snake:
    """Encapsulates the snake's body, its direction and movement rules."""

    DIRECTIONS = {
        "Up": (0, -1),
        "Down": (0, 1),
        "Left": (-1, 0),
        "Right": (1, 0),
    }
    OPPOSITES = {"Up": "Down", "Down": "Up", "Left": "Right", "Right": "Left"}

    def __init__(self, start_cell, start_direction="Right", length=3):
        self.direction = start_direction
        self.pending_direction = start_direction
        self.grow_pending = 0

        cx, cy = start_cell
        dx, dy = self.DIRECTIONS[start_direction]
        # Body is a list of (x, y) grid cells, index 0 is the head.
        # The initial body trails out behind the head so the snake starts
        # with some visible length.
        self.body = [(cx - dx * i, cy - dy * i) for i in range(length)]

    def set_direction(self, new_direction):
        """Queue a direction change for the next tick. Reversing straight
        into the snake's own neck is ignored (classic Snake rule)."""
        if new_direction not in self.DIRECTIONS:
            return
        if len(self.body) > 1 and new_direction == self.OPPOSITES.get(self.direction):
            return
        self.pending_direction = new_direction

    def head(self):
        return self.body[0]

    def occupied_cells(self):
        return set(self.body)

    def move(self, grid_cols, grid_rows):
        """Advance the snake by exactly one grid cell.

        Returns True if the move was legal (snake is still alive), or
        False if it hit a wall or itself (game over).
        """
        self.direction = self.pending_direction
        dx, dy = self.DIRECTIONS[self.direction]
        hx, hy = self.head()
        new_head = (hx + dx, hy + dy)

        # Wall collision
        if not (0 <= new_head[0] < grid_cols and 0 <= new_head[1] < grid_rows):
            return False

        # Self collision. The tail cell is allowed to be "hit" only when
        # the snake is NOT about to grow, because the tail will vacate
        # that cell this same tick.
        cells_to_check = self.body if self.grow_pending > 0 else self.body[:-1]
        if new_head in cells_to_check:
            return False

        self.body.insert(0, new_head)
        if self.grow_pending > 0:
            self.grow_pending -= 1
        else:
            self.body.pop()
        return True

    def grow(self, amount=1):
        self.grow_pending += amount


class Food:
    """Represents the single food pellet on the board."""

    def __init__(self, grid_cols, grid_rows):
        self.grid_cols = grid_cols
        self.grid_rows = grid_rows
        self.position = None

    def respawn(self, occupied_cells):
        """Place the food on a random free cell, avoiding the snake."""
        free_cells = [
            (x, y)
            for x in range(self.grid_cols)
            for y in range(self.grid_rows)
            if (x, y) not in occupied_cells
        ]
        self.position = random.choice(free_cells) if free_cells else None


# ============================================================================
# Main application
# ============================================================================

class SnakeGameApp(tk.Tk):
    """The Tkinter root window and overall game controller.

    Manages two stacked frames (menu screen & game screen), the
    continuous render loop, the fixed-timestep game logic loop, and all
    keyboard / button interactions.
    """

    STATE_MENU = "menu"
    STATE_PLAYING = "playing"
    STATE_PAUSED = "paused"
    STATE_GAMEOVER = "gameover"

    def __init__(self):
        super().__init__()
        self.title("Snake — Modern Edition")
        self.configure(bg=Config.BG_COLOR)
        self.minsize(Config.WINDOW_MIN_WIDTH, Config.WINDOW_MIN_HEIGHT)
        self.geometry("780x820")

        # --- Persistent state --------------------------------------------
        self.high_score_manager = HighScoreManager(Config.HIGH_SCORE_FILE)
        self.high_score = self.high_score_manager.load()

        # --- Game state ----------------------------------------------------
        self.difficulty = "Medium"
        self.cell_size = 20
        self.state = self.STATE_MENU

        self.snake = None
        self.food = None
        self.score = 0
        self.delay = Config.DIFFICULTIES[self.difficulty]["start_delay"]
        self.last_tick_time = time.time()
        self.prev_body = []
        self.curr_body = []

        self._tick_job = None
        self._render_job = None
        self._overlay_canvas_items = []
        self._overlay_widgets = []

        self._build_fonts()
        self._build_layout()
        self._build_menu_frame()
        self._build_game_frame()
        self._bind_keys()

        self.show_menu()
        self._render_loop()  # continuous ~60fps redraw loop

    # ------------------------------------------------------------------
    # One-time UI construction
    # ------------------------------------------------------------------
    def _build_fonts(self):
        self.font_title = tkfont.Font(family=Config.FONT_FAMILY, size=34, weight="bold")
        self.font_subtitle = tkfont.Font(family=Config.FONT_FAMILY, size=13)
        self.font_button = tkfont.Font(family=Config.FONT_FAMILY, size=12, weight="bold")
        self.font_score = tkfont.Font(family=Config.FONT_FAMILY, size=15, weight="bold")
        self.font_hint = tkfont.Font(family=Config.FONT_FAMILY, size=10)
        self.font_overlay_title = tkfont.Font(family=Config.FONT_FAMILY, size=26, weight="bold")
        self.font_overlay_body = tkfont.Font(family=Config.FONT_FAMILY, size=13)

    def _build_layout(self):
        """Two frames (menu & game) stacked in the same grid cell. Whichever
        one is raised via .tkraise() is what the user sees."""
        self.container = tk.Frame(self, bg=Config.BG_COLOR)
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.menu_frame = tk.Frame(self.container, bg=Config.BG_COLOR)
        self.game_frame = tk.Frame(self.container, bg=Config.BG_COLOR)

        for frame in (self.menu_frame, self.game_frame):
            frame.grid(row=0, column=0, sticky="nsew")

    def _build_menu_frame(self):
        f = self.menu_frame
        f.grid_rowconfigure(0, weight=1)
        f.grid_rowconfigure(5, weight=1)
        f.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            f, text="🐍 Snake", font=self.font_title,
            bg=Config.BG_COLOR, fg=Config.TEXT_PRIMARY,
        )
        title.grid(row=1, column=0, pady=(10, 0), sticky="s")

        subtitle = tk.Label(
            f, text="Modern Edition — light, smooth & speedy",
            font=self.font_subtitle, bg=Config.BG_COLOR, fg=Config.TEXT_SECONDARY,
        )
        subtitle.grid(row=2, column=0, pady=(4, 24))

        # Card panel holding difficulty selection, start button & high score.
        card = tk.Frame(
            f, bg=Config.PANEL_COLOR, highlightthickness=1,
            highlightbackground=Config.BORDER_COLOR,
        )
        card.grid(row=3, column=0, ipadx=30, ipady=24)

        tk.Label(
            card, text="Choose Difficulty", font=self.font_button,
            bg=Config.PANEL_COLOR, fg=Config.TEXT_PRIMARY,
        ).pack(pady=(0, 12))

        diff_row = tk.Frame(card, bg=Config.PANEL_COLOR)
        diff_row.pack(pady=(0, 20))

        self.difficulty_buttons = {}
        for name, cfg in Config.DIFFICULTIES.items():
            btn = tk.Button(
                diff_row, text=f"{cfg['icon']}  {name}", font=self.font_button,
                width=10, relief="flat", bd=0, cursor="hand2",
                command=lambda n=name: self._select_difficulty(n),
            )
            btn.pack(side="left", padx=6)
            self.difficulty_buttons[name] = btn

        self.start_button = tk.Button(
            card, text="▶  Start Game", font=self.font_button,
            bg=Config.ACCENT, fg="white", activebackground=Config.ACCENT_DARK,
            activeforeground="white", relief="flat", bd=0, cursor="hand2",
            padx=30, pady=10, command=self.start_game,
        )
        self.start_button.pack(pady=(0, 16))

        self.high_score_label = tk.Label(
            card, text=f"🏆 High Score: {self.high_score}", font=self.font_subtitle,
            bg=Config.PANEL_COLOR, fg=Config.TEXT_SECONDARY,
        )
        self.high_score_label.pack()

        hint = tk.Label(
            f, text="Controls: Arrow Keys or W A S D   •   P = Pause   •   R = Restart",
            font=self.font_hint, bg=Config.BG_COLOR, fg=Config.TEXT_SECONDARY,
        )
        hint.grid(row=4, column=0, pady=(24, 0))

        self._select_difficulty(self.difficulty)

    def _build_game_frame(self):
        f = self.game_frame
        f.grid_rowconfigure(1, weight=1)
        f.grid_columnconfigure(0, weight=1)

        top_bar = tk.Frame(f, bg=Config.BG_COLOR)
        top_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        top_bar.grid_columnconfigure(1, weight=1)

        self.score_label = tk.Label(
            top_bar, text="Score: 0", font=self.font_score,
            bg=Config.BG_COLOR, fg=Config.TEXT_PRIMARY,
        )
        self.score_label.grid(row=0, column=0, sticky="w")

        self.difficulty_label = tk.Label(
            top_bar, text="", font=self.font_subtitle,
            bg=Config.BG_COLOR, fg=Config.TEXT_SECONDARY,
        )
        self.difficulty_label.grid(row=0, column=1)

        self.high_score_game_label = tk.Label(
            top_bar, text=f"🏆 {self.high_score}", font=self.font_score,
            bg=Config.BG_COLOR, fg=Config.TEXT_SECONDARY,
        )
        self.high_score_game_label.grid(row=0, column=2, sticky="e")

        canvas_container = tk.Frame(f, bg=Config.BG_COLOR)
        canvas_container.grid(row=1, column=0, sticky="nsew", padx=20, pady=10)
        canvas_container.grid_rowconfigure(0, weight=1)
        canvas_container.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            canvas_container, bg=Config.PANEL_COLOR, highlightthickness=1,
            highlightbackground=Config.BORDER_COLOR,
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        bottom_bar = tk.Frame(f, bg=Config.BG_COLOR)
        bottom_bar.grid(row=2, column=0, pady=(0, 16))
        tk.Label(
            bottom_bar,
            text="Arrow Keys / WASD to move   •   P = Pause   •   R = Restart   •   Esc = Menu",
            font=self.font_hint, bg=Config.BG_COLOR, fg=Config.TEXT_SECONDARY,
        ).pack()

    def _bind_keys(self):
        movement_keys = {
            "Up": "Up", "w": "Up", "W": "Up",
            "Down": "Down", "s": "Down", "S": "Down",
            "Left": "Left", "a": "Left", "A": "Left",
            "Right": "Right", "d": "Right", "D": "Right",
        }
        for key, direction in movement_keys.items():
            self.bind_all(
                f"<KeyPress-{key}>", lambda e, d=direction: self._on_direction_key(d)
            )

        self.bind_all("<KeyPress-p>", lambda e: self.toggle_pause())
        self.bind_all("<KeyPress-P>", lambda e: self.toggle_pause())
        self.bind_all("<KeyPress-r>", lambda e: self._on_restart_key())
        self.bind_all("<KeyPress-R>", lambda e: self._on_restart_key())
        self.bind_all("<Escape>", lambda e: self.show_menu())
        self.bind_all("<Return>", lambda e: self._on_enter_key())

    # ------------------------------------------------------------------
    # Keyboard handlers
    # ------------------------------------------------------------------
    def _on_direction_key(self, direction):
        if self.state == self.STATE_PLAYING and self.snake:
            self.snake.set_direction(direction)

    def _on_restart_key(self):
        if self.state in (self.STATE_GAMEOVER, self.STATE_PAUSED, self.STATE_PLAYING):
            self.start_game()

    def _on_enter_key(self):
        if self.state == self.STATE_MENU:
            self.start_game()

    # ------------------------------------------------------------------
    # Menu interactions
    # ------------------------------------------------------------------
    def _select_difficulty(self, name):
        self.difficulty = name
        for n, btn in self.difficulty_buttons.items():
            if n == name:
                btn.configure(
                    bg=Config.ACCENT, fg="white",
                    activebackground=Config.ACCENT_DARK, activeforeground="white",
                )
            else:
                btn.configure(
                    bg=Config.BORDER_COLOR, fg=Config.TEXT_PRIMARY,
                    activebackground=Config.BORDER_COLOR, activeforeground=Config.TEXT_PRIMARY,
                )

    # ------------------------------------------------------------------
    # Screen / state transitions
    # ------------------------------------------------------------------
    def show_menu(self):
        self.state = self.STATE_MENU
        self._cancel_tick()
        self._clear_overlay()
        self.high_score_label.configure(text=f"🏆 High Score: {self.high_score}")
        self.menu_frame.tkraise()

    def start_game(self):
        self._cancel_tick()
        self._clear_overlay()
        self.game_frame.tkraise()
        self.canvas.focus_set()

        start_cell = (Config.GRID_COLS // 2, Config.GRID_ROWS // 2)
        self.snake = Snake(start_cell, "Right", length=3)
        self.food = Food(Config.GRID_COLS, Config.GRID_ROWS)
        self.food.respawn(self.snake.occupied_cells())

        self.prev_body = list(self.snake.body)
        self.curr_body = list(self.snake.body)

        self.score = 0
        diff_cfg = Config.DIFFICULTIES[self.difficulty]
        self.delay = diff_cfg["start_delay"]
        self.state = self.STATE_PLAYING

        self.score_label.configure(text="Score: 0")
        self.difficulty_label.configure(text=f"{diff_cfg['icon']} {self.difficulty}")
        self.high_score_game_label.configure(text=f"🏆 {self.high_score}")

        self.last_tick_time = time.time()
        self._schedule_tick()

    def toggle_pause(self):
        if self.state == self.STATE_PLAYING:
            self.state = self.STATE_PAUSED
            self._cancel_tick()
            self._show_pause_overlay()
        elif self.state == self.STATE_PAUSED:
            self.state = self.STATE_PLAYING
            self._clear_overlay()
            self.last_tick_time = time.time()
            self._schedule_tick()

    def end_game(self):
        self.state = self.STATE_GAMEOVER
        self._cancel_tick()
        if self.score > self.high_score:
            self.high_score = self.score
            self.high_score_manager.save(self.high_score)
            self.high_score_game_label.configure(text=f"🏆 {self.high_score}")
        self._show_gameover_overlay()

    # ------------------------------------------------------------------
    # Fixed-timestep game logic loop
    # ------------------------------------------------------------------
    def _schedule_tick(self):
        self._tick_job = self.after(self.delay, self._tick)

    def _cancel_tick(self):
        if self._tick_job is not None:
            try:
                self.after_cancel(self._tick_job)
            except ValueError:
                pass
            self._tick_job = None

    def _tick(self):
        """Advance the game simulation by exactly one grid step."""
        if self.state != self.STATE_PLAYING:
            return

        self.prev_body = list(self.snake.body)
        alive = self.snake.move(Config.GRID_COLS, Config.GRID_ROWS)
        self.curr_body = list(self.snake.body)

        if not alive:
            self.end_game()
            return

        # Did the snake reach the food this step?
        if self.food.position and self.snake.head() == self.food.position:
            self.snake.grow(1)
            self.score += 10
            diff_cfg = Config.DIFFICULTIES[self.difficulty]
            self.delay = max(diff_cfg["min_delay"], self.delay - diff_cfg["step"])
            self.food.respawn(self.snake.occupied_cells())
            self.score_label.configure(text=f"Score: {self.score}")

        self.last_tick_time = time.time()
        self._schedule_tick()

    # ------------------------------------------------------------------
    # Responsive layout
    # ------------------------------------------------------------------
    def _on_canvas_resize(self, event):
        """Recompute how many pixels each grid cell should occupy so the
        play field always fits and centers itself inside the canvas,
        regardless of the window size."""
        cell_w = event.width // Config.GRID_COLS
        cell_h = event.height // Config.GRID_ROWS
        self.cell_size = max(Config.MIN_CELL_SIZE, min(cell_w, cell_h))

        # Keep overlays correctly sized/centered if one is currently shown.
        if self.state == self.STATE_PAUSED:
            self._show_pause_overlay()
        elif self.state == self.STATE_GAMEOVER:
            self._show_gameover_overlay()

    # ------------------------------------------------------------------
    # Continuous render loop (runs at ~60fps regardless of game speed,
    # producing smooth interpolated motion between logic ticks)
    # ------------------------------------------------------------------
    def _render_loop(self):
        self._render()
        self._render_job = self.after(16, self._render_loop)

    def _render(self):
        if self.state in (self.STATE_PLAYING, self.STATE_PAUSED, self.STATE_GAMEOVER):
            self._draw_game()
            if self.state in (self.STATE_PAUSED, self.STATE_GAMEOVER):
                self._raise_overlay()

    def _interp_t(self):
        """Fraction (0..1) of the way we are between the previous logic
        tick and the next one, used to smoothly slide the snake."""
        elapsed = time.time() - self.last_tick_time
        t = elapsed / (self.delay / 1000.0) if self.delay else 1.0
        return max(0.0, min(1.0, t))

    def _interpolated_positions(self):
        prev, curr = self.prev_body, self.curr_body
        if not curr:
            return []
        if not prev or len(prev) != len(curr):
            return curr
        t = self._interp_t()
        positions = []
        for (px, py), (cx, cy) in zip(prev, curr):
            if abs(cx - px) > 1 or abs(cy - py) > 1:
                # Non-adjacent cells (shouldn't normally happen) -> snap.
                positions.append((cx, cy))
            else:
                positions.append((px + (cx - px) * t, py + (cy - py) * t))
        return positions

    def _draw_game(self):
        """Redraw the play field. Only items tagged 'game' are cleared
        each frame so that overlay widgets (pause/game-over) persist."""
        self.canvas.delete("game")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w <= 1 or h <= 1 or not self.snake:
            return

        cs = self.cell_size
        grid_w = cs * Config.GRID_COLS
        grid_h = cs * Config.GRID_ROWS
        ox = (w - grid_w) // 2
        oy = (h - grid_h) // 2

        # Subtle background grid lines.
        for i in range(Config.GRID_COLS + 1):
            x = ox + i * cs
            self.canvas.create_line(
                x, oy, x, oy + grid_h, fill=Config.BORDER_COLOR, tags="game"
            )
        for j in range(Config.GRID_ROWS + 1):
            y = oy + j * cs
            self.canvas.create_line(
                ox, y, ox + grid_w, y, fill=Config.BORDER_COLOR, tags="game"
            )

        # Food, drawn with a soft "glow" halo behind it.
        if self.food and self.food.position:
            fx, fy = self.food.position
            cx = ox + fx * cs + cs / 2
            cy = oy + fy * cs + cs / 2
            r = cs * 0.40
            self.canvas.create_oval(
                cx - r * 1.5, cy - r * 1.5, cx + r * 1.5, cy + r * 1.5,
                fill=Config.FOOD_GLOW, outline="", tags="game",
            )
            self.canvas.create_oval(
                cx - r, cy - r, cx + r, cy + r,
                fill=Config.FOOD_COLOR, outline="", tags="game",
            )

        # Snake body, drawn from tail to head so the head ends up on top.
        positions = self._interpolated_positions()
        n = len(positions)
        for display_index, (gx, gy) in enumerate(reversed(positions)):
            true_index = n - 1 - display_index  # 0 == head
            x1 = ox + gx * cs + 1
            y1 = oy + gy * cs + 1
            x2 = x1 + cs - 2
            y2 = y1 + cs - 2
            is_head = true_index == 0
            if is_head:
                color = Config.SNAKE_HEAD
            else:
                color = Config.SNAKE_BODY if true_index % 2 == 0 else Config.SNAKE_BODY_ALT
            self._rounded_rect(x1, y1, x2, y2, radius=cs * 0.32, fill=color, outline="", tags="game")

        if positions:
            self._draw_snake_eyes(positions[0], ox, oy, cs)

    def _rounded_rect(self, x1, y1, x2, y2, radius, **kwargs):
        """Draw a rounded rectangle using a smoothed polygon (Tkinter has
        no native rounded-rect primitive)."""
        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kwargs)

    def _draw_snake_eyes(self, head_pos, ox, oy, cs):
        gx, gy = head_pos
        cx = ox + gx * cs + cs / 2
        cy = oy + gy * cs + cs / 2
        direction = self.snake.direction
        offset = cs * 0.18
        eye_r = max(1.5, cs * 0.09)

        if direction in ("Left", "Right"):
            forward = offset if direction == "Right" else -offset
            eyes = [(cx + forward * 0.5, cy - offset), (cx + forward * 0.5, cy + offset)]
        else:
            forward = offset if direction == "Down" else -offset
            eyes = [(cx - offset, cy + forward * 0.5), (cx + offset, cy + forward * 0.5)]

        for ex, ey in eyes:
            self.canvas.create_oval(
                ex - eye_r, ey - eye_r, ex + eye_r, ey + eye_r,
                fill="white", outline="", tags="game",
            )
            self.canvas.create_oval(
                ex - eye_r * 0.5, ey - eye_r * 0.5, ex + eye_r * 0.5, ey + eye_r * 0.5,
                fill="#222222", outline="", tags="game",
            )

    # ------------------------------------------------------------------
    # Pause / Game Over overlays
    # (Created once when the state changes, NOT every render frame, so
    # embedded buttons don't flicker or lose focus.)
    # ------------------------------------------------------------------
    def _clear_overlay(self):
        for item in self._overlay_canvas_items:
            self.canvas.delete(item)
        for widget in self._overlay_widgets:
            widget.destroy()
        self._overlay_canvas_items = []
        self._overlay_widgets = []

    def _raise_overlay(self):
        for item in self._overlay_canvas_items:
            self.canvas.tag_raise(item)

    def _make_overlay_button(self, text, bg, fg, command):
        return tk.Button(
            self.canvas, text=text, font=self.font_button,
            bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
            relief="flat", bd=0, cursor="hand2", padx=22, pady=9,
            command=command,
        )

    def _show_pause_overlay(self):
        self._clear_overlay()
        w = max(self.canvas.winfo_width(), 1)
        h = max(self.canvas.winfo_height(), 1)

        rect = self.canvas.create_rectangle(
            0, 0, w, h, fill=Config.TEXT_PRIMARY, stipple="gray50", outline=""
        )
        title = self.canvas.create_text(
            w / 2, h / 2 - 70, text="⏸  Paused",
            font=self.font_overlay_title, fill=Config.OVERLAY_TEXT,
        )
        self._overlay_canvas_items = [rect, title]

        resume_btn = self._make_overlay_button(
            "▶  Resume", Config.ACCENT, "white", self.toggle_pause
        )
        restart_btn = self._make_overlay_button(
            "🔄  Restart", Config.BORDER_COLOR, Config.TEXT_PRIMARY, self.start_game
        )
        menu_btn = self._make_overlay_button(
            "🏠  Main Menu", Config.BORDER_COLOR, Config.TEXT_PRIMARY, self.show_menu
        )

        self._overlay_canvas_items.append(self.canvas.create_window(w / 2, h / 2 - 10, window=resume_btn))
        self._overlay_canvas_items.append(self.canvas.create_window(w / 2, h / 2 + 40, window=restart_btn))
        self._overlay_canvas_items.append(self.canvas.create_window(w / 2, h / 2 + 90, window=menu_btn))
        self._overlay_widgets = [resume_btn, restart_btn, menu_btn]

    def _show_gameover_overlay(self):
        self._clear_overlay()
        w = max(self.canvas.winfo_width(), 1)
        h = max(self.canvas.winfo_height(), 1)

        is_new_high = self.score > 0 and self.score >= self.high_score
        title_text = "🎉  New High Score!" if is_new_high else "💀  Game Over"

        rect = self.canvas.create_rectangle(
            0, 0, w, h, fill=Config.TEXT_PRIMARY, stipple="gray50", outline=""
        )
        title = self.canvas.create_text(
            w / 2, h / 2 - 95, text=title_text,
            font=self.font_overlay_title, fill=Config.OVERLAY_TEXT,
        )
        score_text = self.canvas.create_text(
            w / 2, h / 2 - 50,
            text=f"Score: {self.score}     🏆 Best: {self.high_score}",
            font=self.font_overlay_body, fill=Config.OVERLAY_TEXT,
        )
        self._overlay_canvas_items = [rect, title, score_text]

        restart_btn = self._make_overlay_button(
            "🔄  Play Again", Config.ACCENT, "white", self.start_game
        )
        menu_btn = self._make_overlay_button(
            "🏠  Main Menu", Config.BORDER_COLOR, Config.TEXT_PRIMARY, self.show_menu
        )

        self._overlay_canvas_items.append(self.canvas.create_window(w / 2, h / 2 + 10, window=restart_btn))
        self._overlay_canvas_items.append(self.canvas.create_window(w / 2, h / 2 + 60, window=menu_btn))
        self._overlay_widgets = [restart_btn, menu_btn]


# ============================================================================
# Entry point
# ============================================================================

if __name__ == "__main__":
    app = SnakeGameApp()
    app.mainloop()