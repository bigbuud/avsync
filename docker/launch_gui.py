"""Start the unmodified AVSync_GUI with a modern look (Sun Valley ttk theme).

The upstream GUI is left untouched so it stays easy to update. This launcher
builds the window, then restyles it: theme, fonts, contrast and a dark/light
switch. If anything about theming fails, the plain GUI is started instead.

Environment:
  AVSYNC_THEME   "dark" (default) or "light"
  AVSYNC_FONT    font family (default "Inter", falls back to "DejaVu Sans")
  AVSYNC_FONT_SIZE  base font size in points (default 10)
"""
import os
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import AVSync_GUI  # noqa: E402  (upstream module, imported as-is)

try:
    import sv_ttk
except Exception:  # theme package missing: run the stock GUI
    sv_ttk = None

# Muted help text in the upstream GUI is hard-coded as #666, unreadable on dark.
MUTED = {"dark": "#9a9a9a", "light": "#666666"}
LOG_COLORS = {
    "dark": dict(bg="#161616", fg="#d8d8d8", insertbackground="#d8d8d8"),
    "light": dict(bg="#fafafa", fg="#202020", insertbackground="#202020"),
}


def _pick_font(root):
    wanted = os.environ.get("AVSYNC_FONT", "Inter")
    families = set(tkfont.families(root))
    for name in (wanted, "Inter", "DejaVu Sans"):
        if name in families:
            return name
    return tkfont.nametofont("TkDefaultFont").actual("family")


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def _set_fonts(root, family, size):
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        tkfont.nametofont(name).configure(family=family, size=size)
    tkfont.nametofont("TkFixedFont").configure(size=size - 1)

    # Section headers in the upstream code use an explicit small bold font.
    bold = tkfont.Font(root=root, family=family, size=size, weight="bold")
    for w in _walk(root):
        if isinstance(w, ttk.Label):
            try:
                f = str(w.cget("font"))
            except tk.TclError:
                continue
            if "bold" in f:
                w.configure(font=bold)
    root._avsync_bold_font = bold  # keep a reference so it is not garbage collected


def _apply_theme(root, mode):
    sv_ttk.set_theme(mode, root)
    muted = MUTED[mode]
    for w in _walk(root):
        if isinstance(w, ttk.Label):
            try:
                fg = str(w.cget("foreground"))
            except tk.TclError:
                continue
            if fg.lower() in ("#666", "#666666", muted.lower(), MUTED["dark"].lower()):
                w.configure(foreground=muted)
        elif isinstance(w, tk.Text) and not isinstance(w, ttk.Widget):
            w.configure(relief="flat", borderwidth=0, padx=8, pady=6, **LOG_COLORS[mode])
    root._avsync_mode = mode


def modernize(root):
    mode = os.environ.get("AVSYNC_THEME", "dark").lower()
    mode = mode if mode in ("dark", "light") else "dark"

    family = _pick_font(root)
    size = int(os.environ.get("AVSYNC_FONT_SIZE", "10"))

    _apply_theme(root, mode)   # theme first, then our fonts on top of it
    _set_fonts(root, family, size)
    _apply_theme(root, mode)   # re-run so recolouring sees the final widgets

    # Dark/light switch, top right of the window.
    var = tk.BooleanVar(value=(mode == "dark"))

    def toggle():
        _apply_theme(root, "dark" if var.get() else "light")

    banner = next(
        (w for w in root.winfo_children()
         if isinstance(w, ttk.Frame)
         and any(isinstance(c, ttk.Label) and str(c.cget("text")).startswith("Dependencies")
                 for c in w.winfo_children())),
        None,
    )
    if banner is not None:
        switch = ttk.Checkbutton(banner, text="Dark mode", style="Switch.TCheckbutton",
                                 variable=var, command=toggle)
        switch.pack(side="right", padx=(0, 10))
    else:  # layout changed upstream: float it instead of hiding the feature
        switch = ttk.Checkbutton(root, text="Dark mode", style="Switch.TCheckbutton",
                                 variable=var, command=toggle)
        switch.place(relx=1.0, y=2, x=-8, anchor="ne")

    # Real progress: overall + current-step bars, and tqdm lines update in place.
    try:
        import progress_ui
        progress_ui.install(root, getattr(root, "_avsync_bold_font", None))
    except Exception as exc:
        print(f"[launch_gui] progress display skipped: {exc}", file=sys.stderr)

    # Give the options tabs more room than the log (the log can scroll, the
    # option forms are the part people actually work in).
    paned = next((w for w in _walk(root) if isinstance(w, ttk.Panedwindow)), None)
    if paned is not None:
        def set_sash():
            try:
                paned.sashpos(0, int(paned.winfo_height() * 0.64))
            except tk.TclError:
                pass
        root.after(700, set_sash)


def main():
    app = AVSync_GUI.AVSyncGUI()
    if sv_ttk is not None:
        try:
            modernize(app)
        except Exception as exc:  # never block the tool because of cosmetics
            print(f"[launch_gui] theming skipped: {exc}", file=sys.stderr)
    app.mainloop()


if __name__ == "__main__":
    main()
