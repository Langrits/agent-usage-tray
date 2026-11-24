"""팝업 카드의 작은 배지(예: "갱신")에 붙는 설명 창. 마우스를 올리면 보이고, 누르면 고정된다 (한 번에 하나만).

설명 창은 포커스를 가져가지 않는다. 그래도 설명 창을 누르면 닫고 포커스를 팝업에 돌려준다
(팝업은 포커스를 잃으면 닫히므로, 포커스가 설명 창에 남은 채 설명 창이 사라지면 팝업이 닫히지 않게 된다).
"""
from __future__ import annotations

import tkinter as tk

from . import theme, winutil


class Tip:
    def __init__(self, popup):
        self.popup = popup
        self.win: tk.Toplevel | None = None
        self.anchor: tk.Widget | None = None     # 지금 설명을 보여 주는 표시
        self.pinned = False                      # 눌러서 고정했는지 (마우스가 나가도 닫지 않는다)
        self.shown = False

    def _create(self) -> None:
        pal, px = self.popup.app.pal, self.popup.px
        self.win = tk.Toplevel(self.popup.app.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=pal["border"])
        box = tk.Frame(self.win, bg=pal["card"])
        box.pack(fill="both", expand=True, padx=1, pady=1)
        self.title = tk.Label(box, font=(theme.FONT, 9, "bold"), fg=pal["text"], bg=pal["card"], justify="left")
        self.title.pack(anchor="w", padx=px(10), pady=(px(7), 0))
        self.body = tk.Label(box, font=(theme.FONT, 9), fg=pal["text2"], bg=pal["card"], justify="left")
        self.body.pack(anchor="w", padx=px(10), pady=(px(3), px(8)))
        self.win.bind("<ButtonPress>", lambda e: self._close_to_popup())
        self.win.bind("<FocusOut>", lambda e: self.popup.app.root.after(150, self.popup._check_focus))

    def attach(self, widget: tk.Widget, text: tuple[str, str]) -> None:
        """widget에 설명 (제목, 본문)을 붙인다. 글자는 widget.tip을 바꾼 뒤 refresh()로 고친다."""
        widget.tip = text
        widget.bind("<Enter>", lambda e: self.show(widget))
        widget.bind("<Leave>", lambda e: None if self.pinned else self.hide())
        widget.bind("<Button-1>", lambda e: self.toggle_pin(widget) or "break")   # 팝업의 '바깥 누르면 닫기'로 안 넘긴다

    def show(self, anchor: tk.Widget, pin: bool = False) -> None:
        if self.pinned and anchor is self.anchor and not pin:
            return                               # 고정한 설명 위로 마우스가 다시 들어온 경우
        if not self.win:
            self._create()
        self.anchor, self.pinned = anchor, pin
        self._fill()
        self.win.deiconify()
        self.win.lift()
        winutil.round_corners(self.win)
        self.shown = True

    def toggle_pin(self, anchor: tk.Widget) -> None:
        if self.shown and self.pinned and anchor is self.anchor:
            self.hide()
        else:
            self.show(anchor, pin=True)

    def refresh(self, anchor: tk.Widget) -> None:
        """표시의 설명 글자가 바뀌었을 때 열려 있는 설명도 고친다."""
        if self.shown and anchor is self.anchor:
            self._fill()

    def _fill(self) -> None:
        title, body = self.anchor.tip
        self.title.configure(text=title)
        self.body.configure(text=body)
        self._place()

    def _place(self) -> None:
        a, px = self.anchor, self.popup.px
        self.win.update_idletasks()
        w, h = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        ax, ay = a.winfo_rootx(), a.winfo_rooty()
        left, top, right, bottom = winutil.work_area_at(ax, ay)
        x, y = ax - px(4), ay + a.winfo_height() + px(4)
        if y + h > bottom:                       # 아래 공간이 모자라면 표시 위쪽에
            y = ay - h - px(4)
        x = max(left, min(x, right - w))
        y = max(top, y)
        self.win.geometry(f"+{x}+{y}")

    def hide(self) -> None:
        self.anchor, self.pinned = None, False
        if self.win and self.shown:
            self.win.withdraw()
        self.shown = False

    def _close_to_popup(self) -> None:
        self.hide()
        if self.popup.visible and self.popup.win:
            self.popup.win.focus_force()

    def destroy(self) -> None:
        """테마를 바꾸면 새 색으로 다시 만들도록 없앤다."""
        if self.win:
            self.win.destroy()
        self.win, self.anchor, self.pinned, self.shown = None, None, False, False
