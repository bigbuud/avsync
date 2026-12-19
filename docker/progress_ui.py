"""Real progress reporting for the AVSync GUI, without touching upstream code.

The upstream GUI shows a bouncing (indeterminate) bar. The engine, however,
prints stage headers ("===== Audio Synchronization Stage =====") and tqdm bars
("Matching Frames: 45%|...| 450/1000 [00:30<00:40, ...]"). This module reads
that output line by line and drives:

  * an overall bar    - estimate from the pipeline stage (and the episode, in batch mode)
  * a current-step bar - the real tqdm progress, with count, elapsed and time left
  * the log           - tqdm refreshes replace the previous line instead of flooding it

The stage weights below are estimates of how long each stage typically takes,
so the overall percentage is approximate (it is shown with a "~").
"""
import re
import tkinter as tk
from tkinter import ttk

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# tqdm, both default format ("desc: 45%|####| 450/1000 [00:30<00:40, ...]")
# and the engine's custom one ("desc: #### | 12/40 [00:10<00:25]").
BAR = re.compile(
    r"^\s*(?P<desc>.*?)\s*\|\s*(?P<n>\d+)/(?P<t>\d+)\s*\[(?P<el>[^<\]]*)<(?P<rem>[^,\]]*)"
)
EPISODE = re.compile(r"^\[(\d+)/(\d+)\]\s+Processing:\s*(.+)$")
EXIT = re.compile(r"^\[process exited with code (-?\d+)\]")

# (label, text in the stage header, share of the total run: start, end)
STAGES = (
    ("Image pairing", "Image Pairing Stage", 0.00, 0.45),
    ("Uniform sampling", "Uniform Sampling Stage", 0.45, 0.60),
    ("Audio sync", "Audio Synchronization Stage", 0.60, 0.88),
    ("Subtitles", "Subtitle Synchronization Stage", 0.88, 0.92),
    ("Muxing", "Muxing Stage", 0.92, 0.99),
)


def _drives_overall(stage, desc):
    """Only the long, single bars of a stage move the overall estimate."""
    d = desc.lower()
    if stage == "Image pairing":
        return "match" in d
    if stage == "Uniform sampling":
        return True
    if stage == "Audio sync":
        return "processing" in d or "track" in d
    return False


def _clean_time(text):
    text = text.strip()
    return "" if text in ("", "?") else text


class Tracker:
    """Pure parsing/state, no Tk: easy to test."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.stage = None            # label of the current stage
        self.stage_range = None
        self.overall = 0.0           # 0..1 within the current episode, never goes backwards
        self.episode = None          # (index, total, name) in batch mode
        self.step_desc = ""
        self.step_frac = 0.0
        self.step_n = self.step_t = 0
        self.elapsed = self.left = ""
        self.finished = None         # exit code once the process ended
        self.started = False         # True after the first stage/bar was seen
        self.last_bar_desc = None    # description of the last bar line (for in-place log updates)

    # -- derived values -------------------------------------------------
    @property
    def total(self):
        if self.finished == 0:
            return 1.0
        if self.episode:
            i, n, _ = self.episode
            return min(1.0, ((i - 1) + self.overall) / max(n, 1))
        return self.overall

    def info(self):
        if self.finished is not None:
            return "Done" if self.finished == 0 else f"Stopped or failed (exit code {self.finished})"
        parts = []
        if self.episode:
            parts.append(f"Episode {self.episode[0]}/{self.episode[1]}")
        if self.stage:
            parts.append(self.stage)
        if self.step_desc:
            parts.append(self.step_desc)
        if self.step_t:
            parts.append(f"{self.step_n}/{self.step_t}")
        if self.elapsed:
            parts.append(f"{self.elapsed} elapsed")
        if self.left:
            parts.append(f"{self.left} left")
        return "  \u00b7  ".join(parts) if parts else "Starting..."

    # -- input ----------------------------------------------------------
    def feed(self, raw):
        """Feed one output line. Returns 'bar' for a tqdm refresh, 'start' for a new
        job, 'exit' when the process ended, else None."""
        s = ANSI.sub("", raw).strip()
        if not s:
            return None

        if s.startswith("$ "):                       # the GUI echoes the command first
            self.reset()
            return "start"

        m = EXIT.match(s)
        if m:
            self.finished = int(m.group(1))
            self.last_bar_desc = None
            return "exit"

        m = EPISODE.match(s)
        if m:                                         # a new episode in batch mode
            self.reset()
            self.episode = (int(m.group(1)), int(m.group(2)), m.group(3))
            self.started = True
            return None

        m = BAR.match(s)
        if m:
            self._bar(m)
            return "bar"

        self.last_bar_desc = None
        for label, key, start, end in STAGES:
            if key in s:
                if "Failed" in s:
                    break
                self.started = True
                if "Finished" in s:
                    self.overall = max(self.overall, end)
                else:
                    self.stage, self.stage_range = label, (start, end)
                    self.overall = max(self.overall, start)
                    self.step_desc, self.step_frac = "", 0.0
                    self.step_n = self.step_t = 0
                    self.elapsed = self.left = ""
                break
        return None

    def _bar(self, m):
        desc = m.group("desc").split(":")[0].strip()
        n, t = int(m.group("n")), int(m.group("t"))
        frac = (n / t) if t else 0.0
        self.started = True
        self.last_bar_desc = desc
        self.step_desc, self.step_frac = desc, min(frac, 1.0)
        self.step_n, self.step_t = n, t
        self.elapsed, self.left = _clean_time(m.group("el")), _clean_time(m.group("rem"))
        if self.stage_range and _drives_overall(self.stage, desc):
            a, b = self.stage_range
            self.overall = max(self.overall, a + (b - a) * min(frac, 1.0))


class ProgressUI:
    """Connects a Tracker to the GUI's widgets and log."""

    def __init__(self, app, bold_font=None):
        self.app = app
        self.t = Tracker()
        self.indeterminate = True
        self.skip_blank = False

        bar = app.progress                           # upstream's (bouncing) bar
        parent = bar.master
        self.info_var = tk.StringVar(value="Idle")
        self.pct_var = tk.StringVar(value="")

        row = ttk.Frame(parent)
        ttk.Label(row, textvariable=self.info_var).pack(side="left")
        pct = ttk.Label(row, textvariable=self.pct_var)
        if bold_font is not None:
            pct.configure(font=bold_font)
        pct.pack(side="right")
        row.pack(fill="x", padx=6, pady=(2, 2), before=bar)

        self.step_bar = ttk.Progressbar(parent, mode="determinate", maximum=100)
        self.step_bar.pack(fill="x", padx=4, pady=(0, 4), after=bar)

        # upstream calls progress.stop() when the job ends, which resets the bar to 0
        self._orig_stop = bar.stop

        def stop():
            self._orig_stop()
            self._after_stop()

        bar.stop = stop

        self._orig_append = app._append_log
        app._append_log = self.append_log

    # -- log hook -------------------------------------------------------
    def append_log(self, text):
        for line in text.splitlines(True):
            prev_desc = self.t.last_bar_desc
            kind = self.t.feed(line)
            if kind == "start":
                self._set_indeterminate()
            elif self.t.started and self.indeterminate:
                self._activate()
            if kind == "bar":
                if prev_desc is not None and prev_desc == self.t.last_bar_desc:
                    self._drop_last_log_line()
                self.skip_blank = True
                self._orig_append(line if line.endswith("\n") else line + "\n")
            else:
                if not line.strip() and self.skip_blank:
                    continue                          # tqdm's "clear the bar" artefact
                self.skip_blank = False
                self._orig_append(line)
            self._render()

    def _drop_last_log_line(self):
        txt = self.app.log_text
        try:
            txt.delete("end-2l linestart", "end-1c")
        except tk.TclError:
            pass

    # -- widgets --------------------------------------------------------
    def _set_indeterminate(self):
        self.indeterminate = True
        self.skip_blank = False
        self.app.progress.configure(mode="indeterminate")
        self.step_bar.configure(value=0)

    def _activate(self):
        """First real progress seen: stop the bouncing and switch to a real bar."""
        self.indeterminate = False
        self._orig_stop()
        self.app.progress.configure(mode="determinate", maximum=100)

    def _after_stop(self):
        self.indeterminate = False
        self.app.progress.configure(mode="determinate", maximum=100)
        self._render()

    def _render(self):
        t = self.t
        if self.indeterminate:
            self.info_var.set(t.info())
            self.pct_var.set("")
            return
        pct = t.total * 100
        self.app.progress.configure(value=pct)
        self.step_bar.configure(value=100 if t.finished == 0 else t.step_frac * 100)
        self.info_var.set(t.info())
        if t.finished is not None:
            self.pct_var.set("100%" if t.finished == 0 else f"{pct:.0f}%")
        else:
            self.pct_var.set(f"~{pct:.0f}%")


def install(app, bold_font=None):
    return ProgressUI(app, bold_font)
