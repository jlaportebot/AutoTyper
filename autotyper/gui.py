"""The AutoTyper desktop UI (Tkinter).

The window mirrors the workflow: pick a target spot, enter (or paste formatted)
text, tune the speed and how many mistakes to make, then press Go. While typing,
the main window collapses into a small floating control bar.
"""

import logging
import queue
import random
import sys
import threading
import time

from .clipboard import read_clipboard_html
from .editor import StyledText
from .engine import Typist, window_is_gone
from .errors import InputBackendError
from .gui_colors import COLORS
from .input_factory import create_backend, session_warning
from .keys import KEY_ESCAPE, KEY_LEFT_BUTTON
from .pacing import (
    MAX_REST_EVERY_UI,
    MAX_REST_FOR_UI,
    estimate_seconds,
    fmt_time,
    plan_keys,
    rest_settings,
)
from .richtext import (
    Style,
    format_keys,
    has_formatting,
    runs_from_html,
    runs_from_spans,
    spans_from_runs,
)
from .settings import load_settings, save_settings
from .typos import MAX_CATCH_KEYS, MAX_TYPO_PERCENT, typo_settings, weave_typos
from .widgets import Button, Slider
from .window import clamp_geometry, client_geometry, dpi_scale, move_client_to, remap

APP_NAME = "AutoTyper"
WINDOW_WIDTH = 600
WINDOW_HEIGHT = 750
MIN_WIDTH = 500
MIN_HEIGHT = 680
TEXT_BOX_LINES = 6
MINI_WIDTH = 300
MINI_HEIGHT = 128
MINI_MARGIN = 24
MINI_BOTTOM_GAP = 70
TITLE_MAX_CHARS = 42
PICK_TIMEOUT_SECONDS = 30
PICK_ARM_DELAY = 0.4
CLICK_SETTLE_DELAY = 0.3
COUNTDOWN_TICKS = 10
EDITOR_FONT_SIZE = 11
TEXT_FILE_TYPES = [
    ("Text or web page", "*.txt *.md *.html *.htm"),
    ("All files", "*.*"),
]
HTML_SUFFIXES = (".html", ".htm")
FORMAT_HINT = "Formatting kept. Set the font and size in your document before Go."
SIDE_PADDING = 22
TASKBAR_ALLOWANCE = 80
TARGET_GONE_MESSAGE = "The picked window was closed or hidden. Pick the spot again."
STYLE_SHORTCUT_LETTERS = (("b", Style.BOLD), ("i", Style.ITALIC), ("u", Style.UNDERLINE))
DECODE_ERRORS = "replace"
FONT_CANDIDATES = {
    "win32": (
        ("Segoe UI Variable Text", "Segoe UI"),
        ("Cascadia Mono", "Consolas"),
    ),
    "darwin": (
        ("SF Pro Text", "Helvetica Neue", "Arial"),
        ("SF Mono", "Menlo", "Monaco"),
    ),
    "linux": (
        ("Ubuntu", "Cantarell", "DejaVu Sans", "Noto Sans"),
        ("DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono"),
    ),
}
FALLBACK_UI_FONT = "TkDefaultFont"
FALLBACK_MONO_FONT = "TkFixedFont"
ERROR_DIALOG_TITLE = "AutoTyper cannot start"

logger = logging.getLogger(__name__)

STATE_TYPING = "typing"
STATE_PAUSED = "paused"
STATE_RESUMING = "resuming"
STATE_COUNTDOWN = "countdown"
STATE_DONE = "done"
STATE_STOPPED = "stopped"
EVENT_POLL_MS = 40


def font_candidates(platform=None):
    """Preferred ``(ui_fonts, mono_fonts)`` families for a platform, best first."""
    platform = platform or sys.platform
    if platform in FONT_CANDIDATES:
        return FONT_CANDIDATES[platform]
    return FONT_CANDIDATES["linux"]


def _pick_font(available, candidates, fallback):
    """Return the first installed font family from a preference list."""
    for name in candidates:
        if name in available:
            return name
    return fallback


def _shorten_title(title):
    """Trim a window title so it fits the target label."""
    title = title or "window"
    if len(title) < TITLE_MAX_CHARS:
        return title
    return title[: TITLE_MAX_CHARS - 2] + "…"


class AutoTyperApp:
    """Owns the Tk widgets and wires them to the typing engine."""

    def __init__(self, backend=None, rng=None):
        import tkinter as tk

        self.tk = tk
        self.backend = backend or create_backend()
        self.rng = rng or random.Random()
        self.config = load_settings()
        self.formatting = self.config["formatting"]
        self.state = {"spot": None, "handle": None, "typist": None}
        self.events = queue.Queue()
        self.poll_job = None
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=COLORS["bg"])
        self._size_window()
        self.root.attributes("-topmost", True)
        self._build_fonts()
        self._build_ui()
        self._wire_events()
        self.refresh()
        self.session_warning = session_warning()
        self.say(self.session_warning)

    def _px(self, pixels):
        """A pixel size adjusted for the display's DPI."""
        return round(pixels * self.scale)

    def _size_window(self):
        """Set the starting and minimum size, never larger than the screen."""
        self.scale = dpi_scale(self.root)
        room = self.root.winfo_screenheight() - TASKBAR_ALLOWANCE
        self.min_size = (self._px(MIN_WIDTH), min(self._px(MIN_HEIGHT), room))
        height = min(self._px(WINDOW_HEIGHT), room)
        self.saved_geometry = f"{self._px(WINDOW_WIDTH)}x{height}+0+0"
        self.root.geometry(f"{self._px(WINDOW_WIDTH)}x{height}")
        self.root.minsize(*self.min_size)

    def _build_fonts(self):
        """Resolve the UI font families available on this machine."""
        from tkinter import font as tkfont

        families = set(tkfont.families())
        ui_fonts, mono_fonts = font_candidates()
        self.ui = _pick_font(families, ui_fonts, FALLBACK_UI_FONT)
        self.mono = _pick_font(families, mono_fonts, FALLBACK_MONO_FONT)
        self.font_ui = (self.ui, 10)
        self.font_ui_bold = (self.ui, 10, "bold")
        self.font_label = (self.mono, 8)
        self.font_mono = (self.mono, 10)
        self.font_title = (self.ui, 18, "bold")

    def _button(self, parent, text, command, kind="ghost", **kwargs):
        """Create a flat button in the current visual style."""
        return Button(parent, text, command, kind, self.font_ui_bold, **kwargs)

    def _slider(self, parent, label, low, high, value, unit="", on_change=None):
        """Create a horizontal slider in the current visual style."""
        return Slider(
            parent,
            label,
            low,
            high,
            value,
            unit,
            on_change,
            self.font_ui,
            self.font_label,
            self.font_mono,
        )

    def _section(self, parent, number, title):
        """Create a numbered section header and return its body frame."""
        tk = self.tk
        wrap = tk.Frame(parent, bg=COLORS["bg"])
        wrap.pack(fill="x", padx=22, pady=(14, 0))
        head = tk.Frame(wrap, bg=COLORS["bg"])
        head.pack(fill="x")
        tk.Label(
            head, text=number, font=self.font_label, fg=COLORS["accent"], bg=COLORS["bg"]
        ).pack(side="left")
        tk.Label(
            head, text="  " + title.upper(), font=self.font_label, fg=COLORS["dim"], bg=COLORS["bg"]
        ).pack(side="left")
        tk.Frame(head, bg=COLORS["line"], height=1).pack(
            side="left", fill="x", expand=True, padx=(10, 0), pady=(2, 0)
        )
        body = tk.Frame(wrap, bg=COLORS["bg"])
        body.pack(fill="x", pady=(8, 0))
        return wrap, body

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self):
        """Assemble the whole window."""
        tk = self.tk
        self.main_view = tk.Frame(self.root, bg=COLORS["bg"])
        self.main_view.pack(fill="both", expand=True)

        header = tk.Frame(self.main_view, bg=COLORS["bg"])
        header.pack(fill="x", padx=22, pady=(20, 0))
        tk.Label(
            header, text="autotyper", font=self.font_title, fg=COLORS["text"], bg=COLORS["bg"]
        ).pack(side="left")
        tk.Label(header, text="_", font=self.font_title, fg=COLORS["accent"], bg=COLORS["bg"]).pack(
            side="left"
        )
        tk.Label(
            header,
            text="F9 pause · ESC stop",
            font=self.font_label,
            fg=COLORS["dim"],
            bg=COLORS["bg"],
        ).pack(side="right", pady=(8, 0))

        self._build_target_section()
        text_section = self._build_text_section()
        speed_section = self._build_speed_section()
        mistakes_section = self._build_mistakes_section()
        footer = self._build_footer()
        # Pack from the bottom ahead of the editor, so a short window shrinks the
        # editor instead of cutting off the Go button. Focus order is unchanged.
        for widget in (self.message_label, footer, mistakes_section, speed_section):
            widget.pack_configure(side="bottom", before=text_section)
        self._build_mini_bar()

    def _build_target_section(self):
        """Section 01: pick the window and spot to type into."""
        tk = self.tk
        _, body = self._section(self.main_view, "01", "Target")
        self.spot_dot = tk.Label(
            body, text="●", font=self.font_ui, fg=COLORS["line"], bg=COLORS["bg"]
        )
        self.spot_dot.pack(side="left")
        self.spot_label = tk.Label(
            body,
            text="No spot picked",
            font=self.font_ui,
            fg=COLORS["dim"],
            bg=COLORS["bg"],
            anchor="w",
        )
        self.spot_label.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.pick_button = self._button(body, "Pick spot", self.pick)
        self.pick_button.pack(side="right")

    def _build_text_section(self):
        """Section 02: the text editor."""
        tk = self.tk
        wrap, body = self._section(self.main_view, "02", "Text")
        wrap.pack_configure(fill="both", expand=True)
        body.pack_configure(fill="both", expand=True)
        frame = tk.Frame(body, bg=COLORS["line"], padx=1, pady=1)
        frame.pack(fill="both", expand=True)
        self.text_box = tk.Text(
            frame,
            wrap="word",
            undo=True,
            font=(self.ui, EDITOR_FONT_SIZE),
            bg=COLORS["field"],
            fg=COLORS["text"],
            insertbackground=COLORS["accent"],
            selectbackground="#2f3a1a",
            relief="flat",
            padx=12,
            pady=10,
            height=TEXT_BOX_LINES,
            highlightthickness=0,
        )
        self.text_box.pack(fill="both", expand=True)
        self.editor = StyledText(self.text_box, self.ui, EDITOR_FONT_SIZE)
        self.editor.set_runs(runs_from_spans(self.config["text"], self.config["styles"]))

        tools = tk.Frame(body, bg=COLORS["bg"])
        tools.pack(fill="x", pady=(6, 0))
        self.count_label = tk.Label(tools, font=self.font_label, fg=COLORS["dim"], bg=COLORS["bg"])
        self.count_label.pack(side="left")
        self._button(tools, "Clear", self.clear_text).pack(side="right")
        self._button(tools, "Open", self.open_file).pack(side="right", padx=(0, 6))
        self.format_button = self._button(tools, self._format_label(), self.toggle_formatting)
        self.format_button.pack(side="right", padx=(0, 6))
        for button in tools.pack_slaves()[:0:-1]:
            button.lift()
        tools.pack_configure(side="bottom", before=frame)
        return wrap

    def _build_speed_section(self):
        """Section 03: speed, rhythm and start delay."""
        wrap, body = self._section(self.main_view, "03", "Speed & timing")
        self.slider_wpm = self._slider(
            body, "Words / minute", 10, 200, self.config["wpm"], "", self.refresh
        )
        self.slider_variation = self._slider(
            body, "Rhythm", 0, 60, self.config["variation"], "%", self.refresh
        )
        self.slider_delay = self._slider(
            body, "Start delay", 1, 10, self.config["delay"], "s", self.refresh
        )
        for slider in (self.slider_wpm, self.slider_variation, self.slider_delay):
            slider.pack(fill="x", pady=1)
        return wrap

    def _build_mistakes_section(self):
        """Section 04: how often to slip, and how late a slip may be noticed."""
        wrap, body = self._section(self.main_view, "04", "Mistakes & breaks")
        self.slider_typos = self._slider(
            body, "Typos", 0, MAX_TYPO_PERCENT, self.config["typos"], "%", self.refresh
        )
        self.slider_catch = self._slider(
            body, "Catch within", 0, MAX_CATCH_KEYS, self.config["catch"], " keys", self.refresh
        )
        self.slider_rest_every = self._slider(
            body, "Break every", 0, MAX_REST_EVERY_UI, self.config["rest_every"], "s", self.refresh
        )
        self.slider_rest_for = self._slider(
            body, "Break for", 1, MAX_REST_FOR_UI, self.config["rest_for"], "s", self.refresh
        )
        for slider in (
            self.slider_typos,
            self.slider_catch,
            self.slider_rest_every,
            self.slider_rest_for,
        ):
            slider.pack(fill="x", pady=1)
        return wrap

    def rest_settings(self):
        """The break settings chosen with the Break sliders (0 seconds = no breaks)."""
        return rest_settings(self.slider_rest_every.get(), self.slider_rest_for.get())

    def typo_settings(self):
        """The typo settings chosen with the Mistakes sliders."""
        return typo_settings(self.slider_typos.get(), self.slider_catch.get())

    def _build_footer(self):
        """Footer: ETA readout plus the Go button and status line."""
        tk = self.tk
        footer = tk.Frame(self.main_view, bg=COLORS["bg"])
        footer.pack(fill="x", padx=22, pady=(16, 20))
        self.eta_label = tk.Label(footer, font=self.font_mono, fg=COLORS["dim"], bg=COLORS["bg"])
        self.eta_label.pack(side="left")
        self.go_button = self._button(footer, "Go  →", self.go, kind="primary")
        self.go_button.pack(side="right")
        self.message_label = tk.Label(
            self.main_view,
            text="",
            font=self.font_ui,
            fg=COLORS["warn"],
            bg=COLORS["bg"],
            wraplength=self._px(MIN_WIDTH - 2 * SIDE_PADDING),
        )
        self.message_label.pack(fill="x", padx=22, pady=(0, 10))
        return footer

    def _build_mini_bar(self):
        """The floating control bar shown while typing."""
        tk = self.tk
        self.mini = tk.Frame(
            self.root, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["line"]
        )
        row = tk.Frame(self.mini, bg=COLORS["panel"])
        row.pack(fill="x", padx=12, pady=(10, 6))
        self.mini_state = tk.Label(
            row, text="TYPING", font=self.font_label, fg=COLORS["accent"], bg=COLORS["panel"]
        )
        self.mini_state.pack(side="left")
        self.mini_percent = tk.Label(
            row, font=self.font_mono, fg=COLORS["text"], bg=COLORS["panel"]
        )
        self.mini_percent.pack(side="right")
        self.progress_bar = tk.Canvas(self.mini, height=4, bg=COLORS["line"], highlightthickness=0)
        self.progress_bar.pack(fill="x", padx=12)
        self.progress_fill = self.progress_bar.create_rectangle(
            0, 0, 0, 4, fill=COLORS["accent"], width=0
        )
        self.mini_info = tk.Label(
            self.mini, text="", font=self.font_ui, fg=COLORS["dim"], bg=COLORS["panel"], anchor="w"
        )
        self.mini_info.pack(fill="x", padx=12, pady=(6, 0))
        buttons = tk.Frame(self.mini, bg=COLORS["panel"])
        buttons.pack(fill="x", padx=12, pady=(6, 12))
        self.mini_pause = self._button(buttons, "Pause", self.toggle_pause, bg=COLORS["panel"])
        self.mini_pause.pack(side="left")
        self._button(buttons, "Stop", self.stop_typing).pack(side="right")

    def _wire_events(self):
        """Bind the events that need to fire after the widgets exist."""
        self.text_box.bind("<<Modified>>", self._on_text_modified)
        self.text_box.bind("<<Paste>>", self._on_paste)
        modifiers = ("Control", "Command") if sys.platform == "darwin" else ("Control",)
        for modifier in modifiers:
            for letter, style in STYLE_SHORTCUT_LETTERS:
                handler = lambda _event, style=style: self.toggle_style(style)  # noqa: E731
                self.text_box.bind(f"<{modifier}-{letter}>", handler)
                self.text_box.bind(f"<{modifier}-{letter.upper()}>", handler)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.poll_job = self.root.after(EVENT_POLL_MS, self._drain_events)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _on_text_modified(self, _event=None):
        """Refresh the counters whenever the text changes."""
        self.refresh()
        self.text_box.edit_modified(False)

    def update(self):
        """Process pending UI events (used by tests and the worker thread)."""
        self.root.update()

    def current_text(self):
        """Text currently in the editor."""
        return self.text_box.get("1.0", "end-1c")

    def refresh(self):
        """Recompute the character/word counters and the ETA."""
        text = self.current_text()
        words = len(text.split())
        self.count_label.config(text=f"{len(text):,} CHARS · {words:,} WORDS")
        if not text:
            self.eta_label.config(text="")
            return
        seconds = estimate_seconds(
            text,
            self.slider_wpm.get(),
            self.slider_variation.get() / 100,
            self.typo_settings(),
            self.rest_settings(),
        )
        self.eta_label.config(text=f"≈ {fmt_time(seconds)}")

    def editor_runs(self):
        """The editor's text as styled runs."""
        return self.editor.runs()

    def persist(self):
        """Save the current settings, text and its styles to disk."""
        save_settings(
            {
                "wpm": self.slider_wpm.get(),
                "variation": self.slider_variation.get(),
                "delay": self.slider_delay.get(),
                "typos": self.slider_typos.get(),
                "catch": self.slider_catch.get(),
                "rest_every": self.slider_rest_every.get(),
                "rest_for": self.slider_rest_for.get(),
                "formatting": self.formatting,
                "text": self.current_text(),
                "styles": spans_from_runs(self.editor_runs()),
            }
        )

    # ------------------------------------------------------------------
    # formatting
    # ------------------------------------------------------------------
    def _format_label(self):
        """Text of the formatting toggle button."""
        return "Formatting on" if self.formatting else "Formatting off"

    def toggle_formatting(self):
        """Switch between typing bold/italic/underline and typing plain text."""
        self.formatting = not self.formatting
        self.format_button.set(self._format_label())

    def toggle_style(self, style):
        """Bold, italicise or underline the selected text (Ctrl/Command+B, I, U)."""
        self.editor.toggle_style(style)
        return "break"

    def _on_paste(self, _event=None):
        """Paste formatted text with its styles; anything else pastes as usual."""
        if not self.formatting:
            return None
        runs = runs_from_html(read_clipboard_html(self.root) or "")
        if not has_formatting(runs):
            return None
        self.editor.replace_selection(runs)
        self.refresh()
        self.say(FORMAT_HINT, COLORS["accent"])
        return "break"

    def say(self, message, color=None):
        """Show a status message under the main view."""
        self.message_label.config(text=message, fg=color or COLORS["warn"])

    def clear_text(self):
        """Empty the text editor."""
        self.text_box.delete("1.0", "end")
        self.refresh()

    def open_file(self):
        """Load a text file, or a web page with its formatting, into the editor."""
        from tkinter import filedialog

        path = filedialog.askopenfilename(filetypes=TEXT_FILE_TYPES)
        if not path:
            return
        try:
            with open(path, encoding="utf-8", errors=DECODE_ERRORS) as handle:
                content = handle.read().replace("\r\n", "\n")
        except OSError as exc:
            self.say(f"Could not open the file: {exc.strerror or exc}", COLORS["bad"])
            return
        if path.lower().endswith(HTML_SUFFIXES):
            self.editor.set_runs(runs_from_html(content))
        else:
            self.text_box.delete("1.0", "end")
            self.text_box.insert("1.0", content)
        self.refresh()

    # ------------------------------------------------------------------
    # target picking
    # ------------------------------------------------------------------
    def pick(self):
        """Hide the app and let the user click the target text box."""
        self.pick_button.set(enabled=False)
        self.root.iconify()
        threading.Thread(target=self._wait_for_click, daemon=True).start()

    def _wait_for_click(self):
        """Block until the user clicks a spot (or cancels with Escape)."""
        time.sleep(PICK_ARM_DELAY)
        while self.backend.key_down(KEY_LEFT_BUTTON):
            time.sleep(0.01)
        spot = None
        started = time.time()
        while time.time() - started < PICK_TIMEOUT_SECONDS:
            if self.backend.key_down(KEY_ESCAPE):
                break
            if self.backend.key_down(KEY_LEFT_BUTTON):
                spot = self.backend.cursor_pos()
                break
            time.sleep(0.01)
        self.events.put(("pick", spot))

    def _finish_pick(self, spot):
        """Restore the window and record the picked target."""
        self.root.deiconify()
        self.pick_button.set(enabled=True)
        if not spot:
            self.say(f"Pick cancelled. {self.session_warning}".strip())
            return
        self.state["spot"] = spot
        self.state["handle"] = self.backend.root_window_at(*spot)
        title = _shorten_title(self.backend.window_title(self.state["handle"]))
        self.spot_label.config(text=f"{title}   ({spot[0]}, {spot[1]})", fg=COLORS["text"])
        self.spot_dot.config(fg=COLORS["accent"])
        self.say("")

    # ------------------------------------------------------------------
    # run / pause / stop
    # ------------------------------------------------------------------
    def toggle_pause(self):
        """Pause or resume the running session."""
        typist = self.state["typist"]
        if typist:
            typist.toggle()

    def stop_typing(self):
        """Stop the running session."""
        typist = self.state["typist"]
        if typist:
            typist.stop()

    def go(self):
        """Start a typing session."""
        text = self.current_text()
        if not text:
            return self.say("Enter some text first.")
        if not self.state["spot"]:
            return self.say("Pick a spot first.")
        self.persist()
        wpm = self.slider_wpm.get()
        variation = self.slider_variation.get() / 100
        delay = self.slider_delay.get()
        plan = plan_keys(self._keys_to_type(text), wpm, variation, self.rng, self.rest_settings())
        typist = Typist(
            self.backend,
            plan,
            target=self.state["handle"],
            on_progress=self.ui_progress,
            on_state=self.ui_state,
        )
        self.state["typist"] = typist
        self.go_button.set(enabled=False)
        self.show_mini()
        self.ui_progress(0, len(plan))
        threading.Thread(target=self._worker, args=(typist, delay), daemon=True).start()

    def _keys_to_type(self, text):
        """Every key of the session: text, typos and fixes, and style shortcuts."""
        runs = self.editor_runs()
        if self.formatting and has_formatting(runs):
            return format_keys(runs, self.typo_settings(), self.rng)
        return weave_typos(text, self.typo_settings(), self.rng)

    def _worker(self, typist, delay):
        """Background thread: count down, click the spot, then type."""
        try:
            if not self._countdown(typist, delay):
                return
            if window_is_gone(self.backend, self.state["handle"]):
                typist.abort()
                self.events.put(("message", TARGET_GONE_MESSAGE, COLORS["bad"]))
                return
            self.backend.click(*self.state["spot"])
            time.sleep(CLICK_SETTLE_DELAY)
            typist.target = self.backend.foreground()
            self.state["handle"] = typist.target
            typist.run()
        except Exception as exc:  # surfaced to the user in the UI
            self.ui_state(STATE_STOPPED, "0")
            self.events.put(("message", f"Error: {exc}", COLORS["bad"]))

    def _countdown(self, typist, delay):
        """Run the start delay; returns False if the user cancelled."""
        for number in range(delay, 0, -1):
            self.ui_state(STATE_COUNTDOWN, str(number))
            for _ in range(COUNTDOWN_TICKS):
                if self.backend.key_down(KEY_ESCAPE) or typist.stopped:
                    typist.abort()
                    return False
                time.sleep(0.1)
        return True

    # ------------------------------------------------------------------
    # view switching
    # ------------------------------------------------------------------
    def show_mini(self):
        """Collapse the window into the floating control bar."""
        self.root.update_idletasks()
        self.saved_geometry = client_geometry(self.root)
        self.main_view.pack_forget()
        self.mini.pack(fill="both", expand=True)
        self.root.minsize(1, 1)
        width, height = self._px(MINI_WIDTH), self._px(MINI_HEIGHT)
        x = self.root.winfo_screenwidth() - width - MINI_MARGIN
        y = self.root.winfo_screenheight() - height - MINI_BOTTOM_GAP
        spot_x, spot_y = self.state["spot"]
        if self._overlaps_spot(x, y, spot_x, spot_y):
            y = MINI_MARGIN
        remap(self.root, f"{width}x{height}+{x}+{y}", borderless=True)

    def _overlaps_spot(self, x, y, spot_x, spot_y):
        """True if the mini bar would cover the target spot."""
        return (
            x - 10 <= spot_x <= x + self._px(MINI_WIDTH) + 10
            and y - 40 <= spot_y <= y + self._px(MINI_HEIGHT) + 10
        )

    def show_main(self):
        """Restore the full window."""
        self.mini.pack_forget()
        self.main_view.pack(fill="both", expand=True)
        screen = (self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        geometry = clamp_geometry(self.saved_geometry, screen)
        remap(self.root, geometry, borderless=False)
        move_client_to(self.root, geometry)
        self.root.minsize(*self.min_size)
        self.go_button.set(enabled=True)

    # ------------------------------------------------------------------
    # engine callbacks (called from the worker thread)
    # ------------------------------------------------------------------
    def ui_state(self, state, info=""):
        """Reflect engine state changes in the UI (safe from any thread)."""
        self.events.put(("state", state, info))

    def _drain_events(self):
        """Apply queued worker-thread events on the Tk thread."""
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            kind = event[0]
            if kind == "state":
                self._apply_state(event[1], event[2])
            elif kind == "progress":
                self._apply_progress(event[1], event[2])
            elif kind == "message":
                self.say(event[1], event[2])
            elif kind == "pick":
                self._finish_pick(event[1])
        self.poll_job = self.root.after(EVENT_POLL_MS, self._drain_events)

    def _apply_state(self, state, info):
        """Apply a state change to the mini bar and status line."""
        if state == STATE_TYPING:
            self.mini_state.config(text="TYPING", fg=COLORS["accent"])
            self.mini_pause.set("Pause")
            self.mini_info.config(text="F9 pause · Esc stop")
        elif state == STATE_PAUSED:
            self.mini_state.config(text="PAUSED", fg=COLORS["warn"])
            self.mini_pause.set("Resume")
            self.mini_info.config(text=info + " · F9 resume")
        elif state == STATE_RESUMING:
            self.mini_state.config(text=f"RESUMING IN {info}", fg=COLORS["warn"])
            self.mini_info.config(text="Returning to your window…")
        elif state == STATE_COUNTDOWN:
            self.mini_state.config(text=f"STARTING IN {info}", fg=COLORS["dim"])
            self.mini_pause.set("Pause")
            self.mini_info.config(text="Esc to cancel")
        elif state in (STATE_DONE, STATE_STOPPED):
            self.show_main()
            self._report_finished(state, info)

    def _report_finished(self, state, info):
        """Show the final status line after a session ends."""
        if state == STATE_DONE:
            self.say("Done.", COLORS["accent"])
            return
        typed = info.replace("/", " of ")
        self.say(f"Stopped · {typed} characters typed.", COLORS["warn"])

    def ui_progress(self, index, total):
        """Update the progress bar and percentage (safe from any thread)."""
        self.events.put(("progress", index, total))

    def _apply_progress(self, index, total):
        """Redraw the progress bar."""
        width = self.progress_bar.winfo_width()
        self.progress_bar.coords(self.progress_fill, 0, 0, width * index / max(1, total), 4)
        self.mini_percent.config(text=f"{index * 100 // max(1, total)}%")

    def close(self):
        """Persist settings and exit cleanly."""
        self.persist()
        self.stop_typing()
        if self.poll_job is not None:
            self.root.after_cancel(self.poll_job)
            self.poll_job = None
        self.root.destroy()

    def _close_backend(self):
        """Disconnect the input backend if it holds a connection (X11 does)."""
        closer = getattr(self.backend, "close", None)
        if closer is None:
            return
        try:
            closer()
        except OSError as exc:
            logger.warning("Could not close the input backend: %s", exc)

    def run(self):
        """Enter the Tk event loop; the input backend is released when it ends."""
        try:
            self.root.mainloop()
        finally:
            self._close_backend()


def _show_startup_error(error):
    """Tell the user why the app cannot start, in a dialog when a display exists."""
    import tkinter as tk
    from tkinter import messagebox

    logger.error("%s", error)
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(ERROR_DIALOG_TITLE, str(error), parent=root)
        root.destroy()
    except (tk.TclError, OSError) as exc:
        logger.error("No dialog could be shown: %s", exc)


def run():
    """Launch the AutoTyper GUI; returns the process exit code."""
    try:
        app = AutoTyperApp()
    except InputBackendError as error:
        _show_startup_error(error)
        return 1
    app.run()
    return 0


__all__ = ["AutoTyperApp", "run"]
