#!/usr/bin/env python3
"""
DVD Bounce Simulator — corner alignment tester
Requires only Tkinter (Python standard library).
[Space] start/stop   [R] reset
"""
import tkinter as tk
import math

PALETTE = [
    "#FF3366", "#33FF99", "#3399FF", "#FFCC00",
    "#FF6633", "#CC33FF", "#00FFCC", "#FF9900",
    "#66FF33", "#FF33CC",
]

BG        = "#0d0d1a"
PANEL_BG  = "#12122a"
ACCENT    = "#e94560"
INFO_FG   = "#4499cc"
HIGHLIGHT = "#ffff44"


class DVDSimulator:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("DVD Bounce Simulator")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        # ── control vars ─────────────────────────────────────────────────
        self.base_unit  = tk.IntVar(value=20)
        self.scr_w_u    = tk.IntVar(value=32)
        self.scr_h_u    = tk.IntVar(value=18)
        self.logo_w_u   = tk.IntVar(value=4)
        self.logo_h_u   = tk.IntVar(value=2)
        self.angle_var  = tk.DoubleVar(value=45.0)
        self.speed_var  = tk.DoubleVar(value=3.0)
        self.tol_var    = tk.DoubleVar(value=1.0)

        # ── simulation state ─────────────────────────────────────────────
        self.logo_x = self.logo_y = 0.0
        self.vx = self.vy = 0.0
        self.color_idx    = 0
        self.running      = False
        self.after_id     = None
        self.corner_hits  = 0
        self.wall_bounces = 0
        self.frames       = 0

        self._build_ui()
        self._rebuild_canvas()

        self.root.bind("<space>", lambda e: self._toggle())
        self.root.bind("r",       lambda e: self._reset())
        self.root.bind("R",       lambda e: self._reset())

    # ── UI ───────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.panel = tk.Frame(self.root, bg=PANEL_BG, width=290)
        self.panel.pack(side=tk.LEFT, fill=tk.Y, padx=(10, 4), pady=10)
        self.panel.pack_propagate(False)

        self.stage = tk.Frame(self.root, bg=BG)
        self.stage.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                        padx=(4, 10), pady=10)

        self._build_panel(self.panel)

    def _build_panel(self, p):

        def sep():
            tk.Frame(p, bg="#2a2a55", height=1).pack(
                fill=tk.X, padx=6, pady=(10, 3))

        def section(txt):
            tk.Label(p, text=txt, bg=PANEL_BG, fg=ACCENT,
                     font=("Courier", 8, "bold")).pack(anchor=tk.W, padx=10)

        def info_lbl(attr, **kw):
            lbl = tk.Label(p, text="", bg=PANEL_BG, fg=INFO_FG,
                           font=("Courier", 8), anchor=tk.W, **kw)
            lbl.pack(anchor=tk.W, padx=14)
            setattr(self, attr, lbl)

        def spin(label, var, lo, hi, unit, dec=0, step=1):
            row = tk.Frame(p, bg=PANEL_BG)
            row.pack(fill=tk.X, padx=10, pady=2)
            tk.Label(row, text=f"{label}:", bg=PANEL_BG, fg="#aaa",
                     font=("Courier", 9), width=10,
                     anchor=tk.W).pack(side=tk.LEFT)
            kw = dict(textvariable=var, from_=lo, to=hi, increment=step,
                      width=8, bg="#0a1628", fg="white",
                      insertbackground="white", relief=tk.FLAT,
                      font=("Courier", 9), command=self._on_change)
            if dec:
                kw["format"] = f"%.{dec}f"
            s = tk.Spinbox(row, **kw)
            s.pack(side=tk.LEFT, padx=4)
            s.bind("<Return>",   lambda e: self._on_change())
            s.bind("<FocusOut>", lambda e: self._on_change())
            tk.Label(row, text=unit, bg=PANEL_BG, fg="#555",
                     font=("Courier", 8)).pack(side=tk.LEFT)

        # ── layout ───────────────────────────────────────────────────────
        tk.Label(p, text="DVD BOUNCE SIM", bg=PANEL_BG, fg=ACCENT,
                 font=("Courier", 13, "bold")).pack(pady=(14, 0))
        tk.Label(p, text="corner alignment tester", bg=PANEL_BG,
                 fg="#444", font=("Courier", 8)).pack(pady=(0, 2))
        tk.Label(p, text="[Space] play/stop   [R] reset", bg=PANEL_BG,
                 fg="#333", font=("Courier", 7)).pack(pady=(0, 4))

        sep(); section("BASE UNIT")
        spin("x =", self.base_unit, 1, 500, "px")

        sep(); section("SCREEN SIZE  (multiples of x)")
        spin("Width",  self.scr_w_u, 2, 500, "units")
        spin("Height", self.scr_h_u, 2, 500, "units")
        info_lbl("scr_info")

        sep(); section("LOGO SIZE  (multiples of x)")
        spin("Width",  self.logo_w_u, 1, 200, "units")
        spin("Height", self.logo_h_u, 1, 200, "units")
        info_lbl("logo_info")

        sep(); section("MOTION")
        spin("Angle",  self.angle_var, 0.1, 89.9,
             "°  from horizontal", dec=1, step=0.1)
        spin("Speed",  self.speed_var, 0.1, 500.0,
             "px / frame", dec=1, step=0.5)

        sep(); section("CORNER TOLERANCE")
        spin("±", self.tol_var, 0.5, 100.0, "px", dec=1, step=0.5)

        sep(); section("BOUNCE SPACE")
        info_lbl("bounce_info", justify=tk.LEFT)

        sep(); section("STATISTICS")
        info_lbl("stats_info", justify=tk.LEFT)

        self.flash_lbl = tk.Label(p, text="", bg=PANEL_BG, fg=HIGHLIGHT,
                                   font=("Courier", 9, "bold"))
        self.flash_lbl.pack(pady=3)

        sep()
        self.start_btn = tk.Button(
            p, text="▶  START", command=self._start,
            bg=ACCENT, fg="white", font=("Courier", 10, "bold"),
            relief=tk.FLAT, pady=6, cursor="hand2")
        self.start_btn.pack(fill=tk.X, padx=10, pady=(8, 2))

        self.stop_btn = tk.Button(
            p, text="■  STOP", command=self._stop,
            bg="#333", fg="white", font=("Courier", 10, "bold"),
            relief=tk.FLAT, pady=6, cursor="hand2")
        self.stop_btn.pack(fill=tk.X, padx=10, pady=2)

        tk.Button(p, text="↺  RESET", command=self._reset,
                  bg="#0a1628", fg="#888", font=("Courier", 10, "bold"),
                  relief=tk.FLAT, pady=6, cursor="hand2").pack(
                      fill=tk.X, padx=10, pady=2)

        self._refresh_info()

    # ── info helpers ─────────────────────────────────────────────────────

    def _px(self):
        u = self.base_unit.get()
        return (self.scr_w_u.get()  * u, self.scr_h_u.get()  * u,
                self.logo_w_u.get() * u, self.logo_h_u.get() * u)

    def _refresh_info(self):
        sw, sh, lw, lh = self._px()
        self.scr_info.config( text=f"  = {sw} × {sh} px")
        self.logo_info.config(text=f"  = {lw} × {lh} px")

        bw, bh = sw - lw, sh - lh
        if bw > 0 and bh > 0:
            g = math.gcd(bw, bh)
            rw, rh = bw // g, bh // g
            note   = "  ← every bounce!" if rw == rh else ""
            # at 45°: period = rw + rh - 1 wall contacts before a corner
            period = rw + rh - 1
            self.bounce_info.config(
                text=(f"  size:   {bw} × {bh} px\n"
                      f"  ratio:  {rw} : {rh}  (gcd = {g})\n"
                      f"  @45°:   corner every {period} bounce(s){note}")
            )
        else:
            self.bounce_info.config(text="  ⚠  logo ≥ screen size")

    def _refresh_stats(self):
        b, c = self.wall_bounces, self.corner_hits
        pct  = f"{100 * c / b:.2f}%" if b else "—"
        self.stats_info.config(
            text=(f"  frames:       {self.frames}\n"
                  f"  wall bounces: {b}\n"
                  f"  corner hits:  {c}\n"
                  f"  hit rate:     {pct}")
        )

    # ── canvas ───────────────────────────────────────────────────────────

    def _rebuild_canvas(self):
        for w in self.stage.winfo_children():
            w.destroy()

        sw, sh, lw, lh = self._px()

        self.canvas = tk.Canvas(
            self.stage, width=sw, height=sh,
            bg="#000018", highlightthickness=3,
            highlightbackground="#1a3a6a")
        self.canvas.pack(padx=8, pady=8)

        self.logo_x = self.logo_y = 0.0
        col = PALETTE[self.color_idx % len(PALETTE)]
        self.rect_id = self.canvas.create_rectangle(
            0, 0, lw, lh, fill=col, outline="")
        fs = max(7, lh // 3)
        self.text_id = self.canvas.create_text(
            lw / 2, lh / 2, text="DVD",
            fill="white", font=("Helvetica", fs, "bold"))

        self.corner_hits = self.wall_bounces = self.frames = 0
        self._refresh_stats()

    # ── controls ─────────────────────────────────────────────────────────

    def _on_change(self, *_):
        was = self.running
        if was:
            self._stop()
        self._refresh_info()
        self._rebuild_canvas()
        if was:
            self._start()

    def _toggle(self):
        if self.running:
            self._stop()
        else:
            self._start()

    def _start(self):
        sw, sh, lw, lh = self._px()
        if lw >= sw or lh >= sh:
            return
        ang      = math.radians(self.angle_var.get())
        spd      = self.speed_var.get()
        self.vx  = spd * math.cos(ang)
        self.vy  = spd * math.sin(ang)
        self.running = True
        self.start_btn.config(bg="#555")
        self.stop_btn.config(bg="#00c896")
        self._loop()

    def _stop(self):
        self.running = False
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.start_btn.config(bg=ACCENT)
        self.stop_btn.config(bg="#333")

    def _reset(self):
        self._stop()
        self.color_idx = 0
        self.flash_lbl.config(text="")
        self._rebuild_canvas()

    # ── simulation loop ──────────────────────────────────────────────────

    def _loop(self):
        if not self.running:
            return

        sw, sh, lw, lh = self._px()
        tol = self.tol_var.get()
        mx  = float(sw - lw)
        my  = float(sh - lh)

        nx = self.logo_x + self.vx
        ny = self.logo_y + self.vy
        hx = hy = False

        if nx <= 0:
            nx = -nx;           self.vx =  abs(self.vx); hx = True
        elif nx >= mx:
            nx = 2 * mx - nx;   self.vx = -abs(self.vx); hx = True

        if ny <= 0:
            ny = -ny;           self.vy =  abs(self.vy); hy = True
        elif ny >= my:
            ny = 2 * my - ny;   self.vy = -abs(self.vy); hy = True

        if hx or hy:
            self.wall_bounces += 1
            self.color_idx = (self.color_idx + 1) % len(PALETTE)
            self.canvas.itemconfig(self.rect_id,
                                   fill=PALETTE[self.color_idx])
            ax = (nx <= tol or nx >= mx - tol)
            ay = (ny <= tol or ny >= my - tol)
            if ax and ay:
                self.corner_hits += 1
                self._corner_flash()

        self.logo_x, self.logo_y = nx, ny
        self.canvas.coords(self.rect_id, nx, ny, nx + lw, ny + lh)
        self.canvas.coords(self.text_id, nx + lw / 2, ny + lh / 2)

        self.frames += 1
        if self.frames % 30 == 0:
            self._refresh_stats()

        self.after_id = self.root.after(16, self._loop)

    def _corner_flash(self):
        self.canvas.config(highlightbackground=HIGHLIGHT)
        self.canvas.itemconfig(self.rect_id, outline="white", width=4)
        self.flash_lbl.config(text=f"★  CORNER  #{self.corner_hits}  ★")
        self._refresh_stats()

        def restore():
            try:
                self.canvas.config(highlightbackground="#1a3a6a")
                self.canvas.itemconfig(self.rect_id, outline="", width=0)
                self.flash_lbl.config(text="")
            except tk.TclError:
                pass

        self.root.after(400, restore)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    DVDSimulator().run()
