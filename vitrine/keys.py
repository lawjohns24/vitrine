"""Qt key to QEMU qcode mapping, key combinations and text typing."""

from .qt import Q

QK = {
    Q.Key_Return: "ret",
    Q.Key_Enter: "kp_enter",
    Q.Key_Escape: "esc",
    Q.Key_Backspace: "backspace",
    Q.Key_Tab: "tab",
    Q.Key_Space: "spc",
    Q.Key_Left: "left",
    Q.Key_Right: "right",
    Q.Key_Up: "up",
    Q.Key_Down: "down",
    Q.Key_Home: "home",
    Q.Key_End: "end",
    Q.Key_PageUp: "pgup",
    Q.Key_PageDown: "pgdn",
    Q.Key_Delete: "delete",
    Q.Key_Insert: "insert",
    Q.Key_Shift: "shift",
    Q.Key_Control: "ctrl",
    Q.Key_Alt: "alt",
    Q.Key_AltGr: "alt_r",
    Q.Key_Meta: "meta_l",
    Q.Key_CapsLock: "caps_lock",
    Q.Key_Minus: "minus",
    Q.Key_Equal: "equal",
    Q.Key_BracketLeft: "bracket_left",
    Q.Key_BracketRight: "bracket_right",
    Q.Key_Backslash: "backslash",
    Q.Key_Semicolon: "semicolon",
    Q.Key_Apostrophe: "apostrophe",
    Q.Key_Comma: "comma",
    Q.Key_Period: "dot",
    Q.Key_Slash: "slash",
    Q.Key_QuoteLeft: "grave_accent",
}
for i in range(1, 13):
    QK[getattr(Q, f"Key_F{i}")] = f"f{i}"
for c in "abcdefghijklmnopqrstuvwxyz":
    QK[getattr(Q, f"Key_{c.upper()}")] = c
for d in "0123456789":
    QK[getattr(Q, f"Key_{d}")] = d

# Qt reports the shifted symbol (Key_Exclam), not the key (Key_1), while Shift is down; Shift itself is sent as its own event


SHIFT_BASE = {
    Q.Key_Exclam: "1",
    Q.Key_At: "2",
    Q.Key_NumberSign: "3",
    Q.Key_Dollar: "4",
    Q.Key_Percent: "5",
    Q.Key_AsciiCircum: "6",
    Q.Key_Ampersand: "7",
    Q.Key_ParenLeft: "9",
    Q.Key_ParenRight: "0",
    Q.Key_Underscore: "minus",
    Q.Key_BraceLeft: "bracket_left",
    Q.Key_BraceRight: "bracket_right",
    Q.Key_Bar: "backslash",
    Q.Key_Colon: "semicolon",
    Q.Key_QuoteDbl: "apostrophe",
    Q.Key_Less: "comma",
    Q.Key_Greater: "dot",
    Q.Key_Question: "slash",
    Q.Key_AsciiTilde: "grave_accent",
}


PLAIN = {
    " ": "spc",
    "-": "minus",
    "=": "equal",
    "[": "bracket_left",
    "]": "bracket_right",
    "\\": "backslash",
    ";": "semicolon",
    "'": "apostrophe",
    ",": "comma",
    ".": "dot",
    "/": "slash",
    "\x60": "grave_accent",
    "\n": "ret",
    "\t": "tab",
}


SHIFTED = {
    "!": "1",
    "@": "2",
    "#": "3",
    "$": "4",
    "%": "5",
    "^": "6",
    "&": "7",
    "*": "8",
    "(": "9",
    ")": "0",
    "_": "minus",
    "+": "equal",
    "{": "bracket_left",
    "}": "bracket_right",
    "|": "backslash",
    ":": "semicolon",
    '"': "apostrophe",
    "<": "comma",
    ">": "dot",
    "?": "slash",
    "~": "grave_accent",
}


COMBOS = [
    ("Cmd+Tab (app switcher)", "meta_l+tab"),
    ("Cmd+Space (Spotlight)", "meta_l+spc"),
    ("Cmd+Q (quit app)", "meta_l+q"),
    ("Cmd+W (close window)", "meta_l+w"),
    ("Option+Cmd+Esc (Force Quit)", "alt+meta_l+esc"),
    ("Ctrl+Cmd+Q (lock screen)", "ctrl+meta_l+q"),
    ("Cmd+Shift+3 (screenshot)", "meta_l+shift+3"),
    ("Cmd+Shift+4 (screenshot area)", "meta_l+shift+4"),
    ("Cmd+Shift+H (Home)", "meta_l+shift+h"),
    ("Ctrl+Cmd+F (full screen)", "ctrl+meta_l+f"),
    ("Cmd+, (settings)", "meta_l+comma"),
    ("Esc", "esc"),
]


def ev_key(code, down):
    return {"type": "key", "data": {"down": down, "key": {"type": "qcode", "data": code}}}


def combo_events(spec):
    keys = [k for k in spec.split("+") if k]
    return [[ev_key(k, True)] for k in keys] + [[ev_key(k, False)] for k in reversed(keys)]


def text_events(text):
    steps = []
    for ch in text:
        shift = False
        if ch in PLAIN:
            code = PLAIN[ch]
        elif ch in SHIFTED:
            code, shift = SHIFTED[ch], True
        elif ch.isascii() and ch.isalnum():
            code, shift = ch.lower(), ch.isupper()
        else:
            continue  # shortcut: ASCII only; use the clipboard for anything else
        if shift:
            steps.append([ev_key("shift", True)])
        steps += [[ev_key(code, True)], [ev_key(code, False)]]
        if shift:
            steps.append([ev_key("shift", False)])
    return steps
