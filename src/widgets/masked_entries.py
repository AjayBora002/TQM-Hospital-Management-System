"""
masked_entries.py -- Q07 Feature 1: Input Masking for ABHA, Pincode, and Date fields.
Enforces strict input formatting and Poka-Yoke non-digit rejection.
"""
import tkinter as tk
from tkinter import ttk
import re


class AbhaMaskEntry(ttk.Entry):
    """
    Entry widget that auto-formats 14 digits into Indian ABHA format:
    XX-XXXX-XXXX-XXXX as the user types.
    Poka-Yoke: Non-digits rejected; capped at 14 digits.
    """

    def __init__(self, master, **kwargs):
        self.var = tk.StringVar()
        super().__init__(master, textvariable=self.var, **kwargs)
        self._digits = ""
        self._updating = False

        self.bind("<KeyPress>", self._on_key_press)
        self.bind("<BackSpace>", self._on_backspace)
        self.bind("<Delete>", self._on_delete)
        self.bind("<<Paste>>", self._on_paste)
        self.bind("<Control-v>", self._on_paste)
        self.bind("<Control-V>", self._on_paste)
        self.bind("<Control-a>", self._select_all)
        self.bind("<Control-A>", self._select_all)
        self.var.trace_add("write", self._on_var_write)

    def _update_display(self):
        self._updating = True
        d = self._digits
        if not d:
            formatted = ""
        elif len(d) <= 2:
            formatted = d
        elif len(d) <= 6:
            formatted = f"{d[:2]}-{d[2:]}"
        elif len(d) <= 10:
            formatted = f"{d[:2]}-{d[2:6]}-{d[6:]}"
        else:
            formatted = f"{d[:2]}-{d[2:6]}-{d[6:10]}-{d[10:14]}"
        self.var.set(formatted)
        try:
            self.icursor(tk.END)
        except Exception:
            pass
        self._updating = False

    def _on_key_press(self, event):
        if event.state & 4:
            if event.keysym in ("x", "X"):
                try:
                    self.clipboard_clear()
                    self.clipboard_append(self.var.get())
                except Exception:
                    pass
                self._digits = ""
                self._update_display()
                return "break"
            return

        if event.keysym in (
            "Left", "Right", "Up", "Down", "Home", "End",
            "Tab", "Return", "Escape", "Shift_L", "Shift_R",
            "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock"
        ):
            return

        if event.char:
            if event.char.isdigit():
                try:
                    if self.selection_present():
                        self._digits = ""
                except Exception:
                    pass
                if len(self._digits) < 14:
                    self._digits += event.char
                    self._update_display()
            return "break"

    def _on_backspace(self, event):
        try:
            if self.selection_present():
                self._digits = ""
                self._update_display()
                return "break"
        except Exception:
            pass
        if self._digits:
            self._digits = self._digits[:-1]
            self._update_display()
        return "break"

    def _on_delete(self, event):
        try:
            if self.selection_present():
                self._digits = ""
                self._update_display()
                return "break"
        except Exception:
            pass
        if self._digits:
            self._digits = self._digits[:-1]
            self._update_display()
        return "break"

    def _select_all(self, event=None):
        self.select_range(0, tk.END)
        self.icursor(tk.END)
        return "break"

    def _on_paste(self, event=None):
        try:
            text = self.clipboard_get()
        except Exception:
            return "break"
        self.set(text)
        return "break"

    def _on_var_write(self, *_):
        if self._updating:
            return
        digits = re.sub(r"\D", "", self.var.get())
        self._digits = digits[:14]
        self._update_display()

    def get_digits(self):
        return self._digits

    def get(self):
        return self.var.get()

    def set(self, value):
        digits = re.sub(r"\D", "", str(value or "").strip())
        self._digits = digits[:14]
        self._update_display()


class PincodeMaskEntry(ttk.Entry):
    """
    Entry widget that auto-formats 6 digits into Indian Postal PIN Code:
    XXXXXX (exactly 6 digits).
    Poka-Yoke: Non-digits rejected; capped at 6 digits.
    """

    def __init__(self, master, **kwargs):
        self.var = tk.StringVar()
        super().__init__(master, textvariable=self.var, **kwargs)
        self._digits = ""
        self._updating = False

        self.bind("<KeyPress>", self._on_key_press)
        self.bind("<BackSpace>", self._on_backspace)
        self.bind("<Delete>", self._on_delete)
        self.bind("<<Paste>>", self._on_paste)
        self.bind("<Control-v>", self._on_paste)
        self.bind("<Control-V>", self._on_paste)
        self.bind("<Control-a>", self._select_all)
        self.bind("<Control-A>", self._select_all)
        self.var.trace_add("write", self._on_var_write)

    def _update_display(self):
        self._updating = True
        self.var.set(self._digits[:6])
        try:
            self.icursor(tk.END)
        except Exception:
            pass
        self._updating = False

    def _on_key_press(self, event):
        if event.state & 4:
            if event.keysym in ("x", "X"):
                try:
                    self.clipboard_clear()
                    self.clipboard_append(self.var.get())
                except Exception:
                    pass
                self._digits = ""
                self._update_display()
                return "break"
            return

        if event.keysym in (
            "Left", "Right", "Up", "Down", "Home", "End",
            "Tab", "Return", "Escape", "Shift_L", "Shift_R",
            "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock"
        ):
            return

        if event.char:
            if event.char.isdigit():
                try:
                    if self.selection_present():
                        self._digits = ""
                except Exception:
                    pass
                if len(self._digits) < 6:
                    self._digits += event.char
                    self._update_display()
            return "break"

    def _on_backspace(self, event):
        try:
            if self.selection_present():
                self._digits = ""
                self._update_display()
                return "break"
        except Exception:
            pass
        if self._digits:
            self._digits = self._digits[:-1]
            self._update_display()
        return "break"

    def _on_delete(self, event):
        try:
            if self.selection_present():
                self._digits = ""
                self._update_display()
                return "break"
        except Exception:
            pass
        if self._digits:
            self._digits = self._digits[:-1]
            self._update_display()
        return "break"

    def _select_all(self, event=None):
        self.select_range(0, tk.END)
        self.icursor(tk.END)
        return "break"

    def _on_paste(self, event=None):
        try:
            text = self.clipboard_get()
        except Exception:
            return "break"
        self.set(text)
        return "break"

    def _on_var_write(self, *_):
        if self._updating:
            return
        digits = re.sub(r"\D", "", self.var.get())
        self._digits = digits[:6]
        self._update_display()

    def get_digits(self):
        return self._digits

    def get(self):
        return self.var.get()

    def set(self, value):
        digits = re.sub(r"\D", "", str(value or "").strip())
        self._digits = digits[:6]
        self._update_display()


class DateMaskEntry(ttk.Entry):
    """
    Entry widget that auto-formats 8 digits into ISO 8601 Date:
    YYYY-MM-DD as the user types.
    Poka-Yoke: Non-digits rejected; capped at 8 digits.
    """

    def __init__(self, master, **kwargs):
        self.var = tk.StringVar()
        super().__init__(master, textvariable=self.var, **kwargs)
        self._digits = ""
        self._updating = False

        self.bind("<KeyPress>", self._on_key_press)
        self.bind("<BackSpace>", self._on_backspace)
        self.bind("<Delete>", self._on_delete)
        self.bind("<<Paste>>", self._on_paste)
        self.bind("<Control-v>", self._on_paste)
        self.bind("<Control-V>", self._on_paste)
        self.bind("<Control-a>", self._select_all)
        self.bind("<Control-A>", self._select_all)
        self.var.trace_add("write", self._on_var_write)

    def _update_display(self):
        self._updating = True
        d = self._digits
        if not d:
            formatted = ""
        elif len(d) <= 4:
            formatted = d
        elif len(d) <= 6:
            formatted = f"{d[:4]}-{d[4:]}"
        else:
            formatted = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        self.var.set(formatted)
        try:
            self.icursor(tk.END)
        except Exception:
            pass
        self._updating = False

    def _on_key_press(self, event):
        if event.state & 4:
            if event.keysym in ("x", "X"):
                try:
                    self.clipboard_clear()
                    self.clipboard_append(self.var.get())
                except Exception:
                    pass
                self._digits = ""
                self._update_display()
                return "break"
            return

        if event.keysym in (
            "Left", "Right", "Up", "Down", "Home", "End",
            "Tab", "Return", "Escape", "Shift_L", "Shift_R",
            "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock"
        ):
            return

        if event.char:
            if event.char.isdigit():
                try:
                    if self.selection_present():
                        self._digits = ""
                except Exception:
                    pass
                if len(self._digits) < 8:
                    self._digits += event.char
                    self._update_display()
            return "break"

    def _on_backspace(self, event):
        try:
            if self.selection_present():
                self._digits = ""
                self._update_display()
                return "break"
        except Exception:
            pass
        if self._digits:
            self._digits = self._digits[:-1]
            self._update_display()
        return "break"

    def _on_delete(self, event):
        try:
            if self.selection_present():
                self._digits = ""
                self._update_display()
                return "break"
        except Exception:
            pass
        if self._digits:
            self._digits = self._digits[:-1]
            self._update_display()
        return "break"

    def _select_all(self, event=None):
        self.select_range(0, tk.END)
        self.icursor(tk.END)
        return "break"

    def _on_paste(self, event=None):
        try:
            text = self.clipboard_get()
        except Exception:
            return "break"
        self.set(text)
        return "break"

    def _on_var_write(self, *_):
        if self._updating:
            return
        digits = re.sub(r"\D", "", self.var.get())
        self._digits = digits[:8]
        self._update_display()

    def get_digits(self):
        return self._digits

    def get(self):
        return self.var.get()

    def set(self, value):
        digits = re.sub(r"\D", "", str(value or "").strip())
        self._digits = digits[:8]
        self._update_display()
