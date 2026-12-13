"""Graphical 6-seat table. You sit at the bottom; the coach plays your turns by the book.

Run with `python -m poker_coach.gui`.
"""

import tkinter as tk
from tkinter import simpledialog

from .cards import rank, rank_char, suit, SUIT_SYMBOLS
from .game import PLAYER_TYPES, STREET_NAMES, fmt
from .gui_table import ACTION, HERO, IDLE, NSEATS, WINNER, TableState

SEAT_FRAC = [(0.5, 0.87), (0.13, 0.68), (0.13, 0.25), (0.5, 0.1), (0.87, 0.25), (0.87, 0.68)]  # clockwise from you
SEAT_W, SEAT_H = 150, 60
HERO_DELAY_MS = 450

FELT, RAIL, BG = "#1e6b3a", "#5a3a1e", "#16181d"
SEAT_BG, SEAT_OFF, TEXT, DIM = "#2a2e37", "#1d2026", "#f2f2f2", "#7c828d"
ACCENT, WIN, RED = "#ffcc33", "#4cd97b", "#ff6b6b"

HELP = ("Space deal · Enter confirm · ← undo (entry empty) · Ctrl+Z undo\n"
        "Between hands: click a seat to sit it in/out, right-click for stack, type and BTN.\n"
        "Actions: f fold · x check · c call · r 12 raise to 12 · 12 bet/raise to 12 · 3bb · a all-in")


class TableApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.state = TableState()
        self.selected: set[int] = set()  # winners picked with Shift-click
        self.hero_job = None
        root.title("NLHE Coach — table")
        root.configure(bg=BG)
        self._build()
        self.refresh()

    # ------------------------------------------------------------------ layout
    def _build(self):
        r = self.root
        top = tk.Frame(r, bg=BG)
        top.pack(fill="x", padx=10, pady=(8, 0))
        tk.Label(top, text="Blinds", bg=BG, fg=DIM).pack(side="left")
        self.blinds = tk.Entry(top, width=8, bg=SEAT_BG, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.blinds.insert(0, "0.5/1")
        self.blinds.pack(side="left", padx=4)
        self.blinds.bind("<Return>", self.on_blinds)
        self.blinds.bind("<FocusOut>", self.on_blinds)
        tk.Label(top, text=HELP, bg=BG, fg=DIM, justify="left", font=("TkDefaultFont", 9)).pack(side="left", padx=16)

        bottom = tk.Frame(r, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        self.prompt = tk.Label(bottom, text="", bg=BG, fg=TEXT, font=("TkDefaultFont", 11, "bold"), anchor="w")
        self.prompt.pack(fill="x")
        row = tk.Frame(bottom, bg=BG)
        row.pack(fill="x", pady=4)
        self.entry = tk.Entry(row, width=30, font=("TkFixedFont", 14), bg=SEAT_BG, fg=TEXT,
                              insertbackground=TEXT, relief="flat")
        self.entry.pack(side="left", ipady=4)
        self.entry.bind("<Return>", self.on_enter)
        self.entry.bind("<KP_Enter>", self.on_enter)
        self.entry.bind("<space>", self.on_space)
        self.entry.bind("<Left>", self.on_left)
        self.buttons = []
        for text, cmd in (("Fold", "f"), ("Check / Call", None), ("Raise", "r"), ("All-in", "a")):
            b = tk.Button(row, text=text, command=lambda c=cmd: self.on_button(c), bg=SEAT_BG, fg=TEXT,
                          activebackground="#3a3f4b", activeforeground=TEXT, relief="flat", padx=10)
            b.pack(side="left", padx=4)
            self.buttons.append(b)
        self.error = tk.Label(bottom, text="", bg=BG, fg=RED, anchor="w")
        self.error.pack(fill="x")

        r.bind("<Control-z>", lambda e: self.undo())
        body = tk.Frame(r, bg=BG)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        side = tk.Frame(body, bg=BG, width=360)
        side.pack(side="right", fill="y", padx=(10, 0))
        side.pack_propagate(False)
        self.canvas = tk.Canvas(body, width=760, height=520, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Shift-Button-1>", self.on_shift_click)
        self.canvas.bind("<Button-3>", self.on_right_click)

        tk.Label(side, text="Coach", bg=BG, fg=ACCENT, font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        self.coach_box = tk.Text(side, height=10, wrap="word", bg=SEAT_BG, fg=TEXT, relief="flat",
                                 padx=8, pady=6)
        self.coach_box.pack(fill="both", expand=True)
        self.coach_box.tag_configure("head", foreground=WIN, font=("TkDefaultFont", 11, "bold"))
        self.coach_box.tag_configure("dim", foreground=DIM)
        self.coach_box.tag_configure("plan", foreground="#7fc8ff")
        tk.Label(side, text="Hand", bg=BG, fg=ACCENT, font=("TkDefaultFont", 11, "bold")).pack(anchor="w",
                                                                                          pady=(8, 0))
        self.log_box = tk.Text(side, height=6, wrap="word", bg=SEAT_BG, fg=TEXT, relief="flat",
                               padx=8, pady=6)
        self.log_box.pack(fill="both", expand=True)

        # The entry has its own bindings; these catch the keys when focus is elsewhere.
        r.bind("<space>", lambda e: None if e.widget is self.entry else self.on_space(e))
        r.bind("<Left>", lambda e: None if e.widget is self.entry else self.on_left(e))
        self.entry.focus_set()

    # ------------------------------------------------------------------ input
    def run(self, fn, *args):
        """Call a state change; show its error instead of raising."""
        try:
            fn(*args)
            self.error.config(text="")
            return True
        except ValueError as e:
            self.error.config(text=str(e))
            return False
        finally:
            self.refresh()

    def on_space(self, event):
        if event.widget is self.blinds:
            return None
        if self.state.phase == IDLE and not self.entry.get().strip():
            self.selected.clear()
            self.run(self.state.deal)
            return "break"
        return None

    def on_left(self, event):
        if event.widget is self.blinds:
            return None
        if event.widget is self.entry and self.entry.get():
            return None
        self.undo()
        return "break"

    def undo(self):
        self.selected.clear()
        if not self.state.undo():
            self.error.config(text="Nothing to undo.")
        else:
            self.error.config(text="")
        self.refresh()
        return "break"

    def on_enter(self, _event=None):
        s = self.state
        raw = self.entry.get().strip()
        ok = True
        if s.phase == IDLE:
            ok = self.run(s.deal)
        elif s.phase == "cards":
            ok = self.run(s.set_hole, raw)
        elif s.phase == "board":
            ok = self.run(s.deal_street, raw)
        elif s.phase == ACTION:
            if s.hero_to_act():
                return "break"
            ok = self.run(s.villain_action, raw)
        elif s.phase == WINNER:
            ok = self.run(s.award, sorted(self.selected))
            if ok:
                self.selected.clear()
                self.refresh()
        if ok:
            self.entry.delete(0, "end")
        return "break"

    def on_button(self, cmd):
        s = self.state
        if s.phase != ACTION or s.hero_to_act():
            return
        if cmd is None:
            k = s.hand.next_to_act()
            cmd = "c" if s.hand.to_call(k) else "x"
        if cmd == "r":
            amount = self.entry.get().strip().split()
            if not amount or not amount[-1].replace(".", "").replace("bb", "").isdigit():
                self.entry.delete(0, "end")
                self.entry.insert(0, "r ")
                self.entry.focus_set()
                self.error.config(text="Type the amount to raise to, then Enter.")
                return
            cmd = f"r {amount[-1]}"
        if self.run(s.villain_action, cmd):
            self.entry.delete(0, "end")
        self.entry.focus_set()

    def on_blinds(self, _event=None):
        if self.state.phase == IDLE and self.blinds.get().strip() != f"{fmt(self.state.sb)}/{fmt(self.state.bb)}":
            self.run(self.state.set_blinds, self.blinds.get())
        self.entry.focus_set()

    def geometry(self):
        """Table centre, radii and seat centres for the current canvas size."""
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 360)
        self.cx, self.cy = w / 2, h * 0.48
        self.rx, self.ry = w / 2 - SEAT_W / 2 - 20, h * 0.36
        half = SEAT_W / 2 + 4
        self.pos = [(min(max(fx * w, half), w - half), fy * h) for fx, fy in SEAT_FRAC]

    def seat_at(self, x, y):
        for i, (sx, sy) in enumerate(self.pos):
            if abs(x - sx) <= SEAT_W / 2 + 6 and abs(y - sy) <= SEAT_H / 2 + 40:
                return i
        return None

    def on_click(self, event):
        i = self.seat_at(event.x, event.y)
        self.entry.focus_set()
        if i is None:
            return
        s = self.state
        if s.phase == IDLE:
            self.run(s.toggle, i)
        elif s.phase == WINNER:
            if self.run(s.award, [i]):
                self.selected.clear()
                self.refresh()

    def on_shift_click(self, event):
        i = self.seat_at(event.x, event.y)
        if i is None or self.state.phase != WINNER:
            return "break"
        if i not in self.state.in_hand():
            self.error.config(text=f"{self.state.name(i)} is not in the hand.")
        else:
            self.selected ^= {i}
        self.refresh()
        return "break"

    def on_right_click(self, event):
        i = self.seat_at(event.x, event.y)
        if i is None:
            return
        s = self.state
        if s.phase != IDLE:
            self.error.config(text="Finish the hand first (or undo back to the start).")
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Set stack…", command=lambda: self.ask_stack(i))
        menu.add_command(label="Move BTN here", command=lambda: self.run(s.move_btn, i))
        if i != HERO:
            seat = s.seats[i]
            menu.add_command(label="Sit out" if seat.enabled else "Sit in", command=lambda: self.run(s.toggle, i))
            types = tk.Menu(menu, tearoff=0)
            for t in PLAYER_TYPES:
                types.add_command(label=("● " if seat.ptype == t else "   ") + t,
                                  command=lambda t=t: self.run(s.set_type, i, t))
            menu.add_cascade(label="Type", menu=types)
        menu.tk_popup(event.x_root, event.y_root)

    def ask_stack(self, i):
        s = self.state
        raw = simpledialog.askstring("Stack", f"Stack for {s.name(i)} (chips, or e.g. 150bb):",
                                     initialvalue=fmt(s.seats[i].stack), parent=self.root)
        if raw:
            self.run(s.set_stack, i, raw)
        self.entry.focus_set()

    # ------------------------------------------------------------------ your turn
    def schedule_hero(self):
        if self.state.hero_to_act() and self.hero_job is None:
            self.hero_job = self.root.after(HERO_DELAY_MS, self.play_hero)

    def play_hero(self):
        self.hero_job = None
        if self.state.hero_to_act():
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            try:
                self.run(self.state.hero_auto)
            finally:
                self.root.config(cursor="")

    # ------------------------------------------------------------------ drawing
    def refresh(self):
        s = self.state
        self.prompt.config(text=s.prompt())
        state = "normal" if s.phase == ACTION and not s.hero_to_act() else "disabled"
        for b in self.buttons:
            b.config(state=state)
        self.blinds.config(state="normal" if s.phase == IDLE else "disabled")
        self.draw()
        self.show_coach()
        self.show_log()
        self.schedule_hero()

    def draw(self):
        c, s = self.canvas, self.state
        h = s.hand
        c.delete("all")
        self.geometry()
        CX, CY, rx, ry = self.cx, self.cy, self.rx, self.ry
        c.create_oval(CX - rx, CY - ry, CX + rx, CY + ry, fill=RAIL, outline="")
        c.create_oval(CX - rx + 16, CY - ry + 14, CX + rx - 16, CY + ry - 14, fill=FELT, outline="#2b8a4d",
                      width=2)

        if h:
            street = STREET_NAMES[h.street].upper()
            if s.phase == IDLE:
                street = "HAND OVER"
            c.create_text(CX, CY - 62, text=street, fill="#bfe6cb", font=("TkDefaultFont", 10, "bold"))
            for k, card in enumerate(h.board):
                self.draw_card(CX - 2 * 46 + k * 46, CY - 8, card)
            if s.phase != IDLE:
                c.create_text(CX, CY + 48, text=f"Pot {fmt(h.pot)}  ({fmt(h.pot / h.bb)}bb)", fill=TEXT,
                              font=("TkDefaultFont", 13, "bold"))
        else:
            c.create_text(CX, CY, text="Press Space to deal", fill="#bfe6cb", font=("TkDefaultFont", 14))

        live = s.phase != IDLE and h is not None
        preview = s.preview_labels() if not live else {}
        btn = s.btn if live else (s.seating()[0] if len(s.active()) >= 2 else s.btn)
        to_act = s.to_act()
        for i in range(NSEATS):
            self.draw_seat(i, live, preview, to_act)
        bx, by = self.pos[btn]
        px, py = bx + (CX - bx) * 0.3 + 55, by + (CY - by) * 0.3
        c.create_oval(px - 13, py - 13, px + 13, py + 13, fill="white", outline="#999")
        c.create_text(px, py, text="D", font=("TkDefaultFont", 11, "bold"), fill="black")

        if s.phase == WINNER:
            c.create_text(CX, CY + 80, text="Click the winner", fill=ACCENT, font=("TkDefaultFont", 12, "bold"))

    def draw_seat(self, i, live, preview, to_act):
        c, s = self.canvas, self.state
        h = s.hand
        x, y = self.pos[i]
        CX, CY = self.cx, self.cy
        seat = s.seats[i]
        k = s.hand_index(i) if live else None
        hs = h.seats[k] if k is not None else None

        if live:
            if hs is None:
                title, sub, fill, fg = "Sitting out" if seat.enabled else "Empty", "", SEAT_OFF, DIM
            else:
                title = ("You · " if i == HERO else "") + hs.label
                sub = f"{fmt(hs.stack)}" + ("  ALL-IN" if hs.all_in else "")
                fill, fg = (SEAT_OFF, DIM) if hs.folded else (SEAT_BG, TEXT)
        else:
            if not seat.enabled:
                title, sub, fill, fg = "Empty", "click to sit in", SEAT_OFF, DIM
            elif seat.stack <= 0:
                title, sub, fill, fg = "Out of chips", "right-click → stack", SEAT_OFF, DIM
            else:
                title = ("You · " if i == HERO else "") + preview.get(i, "")
                sub, fill, fg = fmt(seat.stack), SEAT_BG, TEXT
        if seat.ptype != "unknown" and i != HERO and seat.enabled:
            title += f"  ({seat.ptype.upper()})"

        outline, width = "#3a3f4b", 1
        if to_act == i:
            outline, width = ACCENT, 3
        if i in self.selected:
            outline, width = WIN, 3
        if i == HERO:
            outline = ACCENT if to_act == i else "#7fc8ff"
            width = max(width, 2)
        # Cards tucked behind the seat box: yours face up, opponents still in face down.
        if hs is not None:
            cy = y - SEAT_H / 2 - 22 if i in (0, 1, 5) else y + SEAT_H / 2 + 22
            if i == HERO and h.hole:
                for j, card in enumerate(h.hole):
                    self.draw_card(x - 22 + j * 44, cy, card, faded=hs.folded)
            elif not hs.folded:
                for j in range(2):
                    self.draw_back(x - 10 + j * 20, cy)
        c.create_rectangle(x - SEAT_W / 2, y - SEAT_H / 2, x + SEAT_W / 2, y + SEAT_H / 2, fill=fill,
                           outline=outline, width=width)
        c.create_text(x, y - 12, text=title, fill=fg, font=("TkDefaultFont", 11, "bold"))
        c.create_text(x, y + 12, text=sub, fill=fg, font=("TkDefaultFont", 11))

        if hs is None:
            return
        # Chips put in this street, between the seat and the pot.
        if hs.street_bet > 0 and s.phase != IDLE:
            bx, by = x + (CX - x) * 0.5 - 20, y + (CY - y) * 0.5
            c.create_oval(bx - 9, by - 9, bx + 9, by + 9, fill="#d9443f", outline="white", width=2)
            c.create_text(bx + 14, by, text=fmt(hs.street_bet), fill=TEXT, anchor="w",
                          font=("TkDefaultFont", 11, "bold"))

    def draw_card(self, x, y, card, faded=False):
        c = self.canvas
        red = suit(card) in (1, 2)
        color = "#d22" if red else "#111"
        if faded:
            color = "#999"
        c.create_rectangle(x - 20, y - 28, x + 20, y + 28, fill="#f4f4f4" if not faded else "#bbb", outline="#555")
        c.create_text(x, y - 9, text=rank_char(rank(card)), fill=color, font=("TkDefaultFont", 15, "bold"))
        c.create_text(x, y + 12, text=SUIT_SYMBOLS[suit(card)], fill=color, font=("TkDefaultFont", 15))

    def draw_back(self, x, y):
        self.canvas.create_rectangle(x - 14, y - 20, x + 14, y + 20, fill="#2c4a9a", outline="white", width=2)

    def show_coach(self):
        box, adv = self.coach_box, self.state.advice
        box.config(state="normal")
        box.delete("1.0", "end")
        if adv is None:
            box.insert("end", "The coach plays your turns by the book and explains why here.", "dim")
        else:
            box.insert("end", adv.headline + "\n", "head")
            for r in adv.reasons:
                box.insert("end", f"• {r}\n")
            if adv.plan:
                box.insert("end", f"Plan: {adv.plan}\n", "plan")
            box.insert("end", "\n")
            for k, v in adv.numbers:
                box.insert("end", f"{k}: ", "dim")
                box.insert("end", f"{v}\n")
            for story in adv.ranges:
                box.insert("end", "Range: ", "dim")
                box.insert("end", f"{story}\n")
        box.config(state="disabled")

    def show_log(self):
        box = self.log_box
        box.config(state="normal")
        box.delete("1.0", "end")
        box.insert("end", "\n".join(self.state.log))
        box.see("end")
        box.config(state="disabled")


def main():
    root = tk.Tk()
    TableApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
