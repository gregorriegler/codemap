"""draw: helpers for writing a draw.io picture of code.

    from draw import Picture

    p = Picture("Who delivers events", root="path/to/project")
    app = p.area("Application", note="simple_agent/application")
    bus = p.code("SimpleEventBus", role="delivers events to handlers",
                 file="simple_agent/application/event_bus.py", lines=(10, 24), inside=app)
    log = p.box("EventLogger", role="writes events to the log")
    p.arrow(bus, log, "calls", kind="uses")
    p.save("events.drawio")

Things are placed left to right in the order they are made; `p.new_row()`
starts a new row. Boxes inside an area are placed in a row, or a column with
`p.area(..., direction="column")`; `p.new_row(inside=area)` starts a new row
inside a row area.

Standard library only. Code is colored with Pygments when it is installed,
and with a simple built-in colorer when it is not.
"""
import itertools
import html, os, re, sys, textwrap
import xml.etree.ElementTree as ET

CHAR_W, ROW_H, HEAD_H = 7.3, 18, 52
GAP, AREA_PAD, AREA_HEAD, ROW_GAP, LANE_H, FOLDER_GAP = 28, 20, 36, 90, 24, 110
MONO = "Courier New,monospace"
NOTE_CHARS, NOTE_GAP = 64, 6
COLORS = {"keyword": "#cf222e", "builtin": "#0550ae", "string": "#0a3069",
          "comment": "#6e7781", "number": "#0550ae", "focus": "#bc4c00"}

# status -> (line color, fill color): what a step of a refactoring does to a thing
# The only colors with a meaning. Green: added. Red: removed. Orange: look here, this is what we talk about.
STATUS = {"added": ("#1a7f37", "#dafbe1"), "removed": ("#cf222e", "#ffebe9"), "look": ("#bc4c00", "#ffe8cc")}
LEGEND = (("added", "added"), ("removed", "removed"), ("look", "look here"))


def _status(status):
    if status not in STATUS:
        raise ValueError("status must be one of: " + ", ".join(STATUS))
    return STATUS[status]


def _diff_look(line):
    """Inline style for a line made with removed() or added()."""
    status = getattr(line, "status", None)
    if not status:
        return ""
    ink, fill = STATUS[status]
    return "background:%s;color:%s%s;" % (fill, ink, ";text-decoration:line-through" if status == "removed" else "")


class _Diff(str):
    """A line of a class box that a refactoring step removes or adds."""
    status = None


def removed(text):
    """A member line that goes away in this step: shown red and struck through.
    Use inside the fields or methods of `cls`, right above its `added(...)` line."""
    line = _Diff(text)
    line.status = "removed"
    return line


def added(text):
    """A member line that this step adds: shown green."""
    line = _Diff(text)
    line.status = "added"
    return line

# kind -> draw.io style. "has" and "owns" put the diamond at the owner (the start).
ARROWS = {
    "uses":       "endArrow=open;endSize=10;",
    "depends":    "dashed=1;endArrow=open;endSize=10;",
    "inherits":   "endArrow=block;endFill=0;endSize=14;",
    "implements": "dashed=1;endArrow=block;endFill=0;endSize=14;",
    "has":        "startArrow=diamondThin;startFill=0;startSize=16;endArrow=open;endSize=10;",
    "owns":       "startArrow=diamondThin;startFill=1;startSize=16;endArrow=open;endSize=10;",
    "line":       "endArrow=none;",
}

# ---------------------------------------------------------------- coloring code

_KEYWORDS = set("""def class return if elif else for while in not and or is import from as try except
finally raise with yield lambda pass break continue async await None True False self
function const let var new this typeof export default extends implements interface type enum
public private protected static final void null true false throw throws catch switch case
struct fn impl pub use mod match mut trait func package go defer chan map range nil""".split())
_TOKEN = re.compile(r"""(?P<comment>\#.*$|//.*$)|(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')"""
                    r"""|(?P<number>\b\d+(?:\.\d+)?\b)|(?P<word>[A-Za-z_]\w*)""")

def _simple_tokens(line):
    pos = 0
    for m in _TOKEN.finditer(line):
        if m.start() > pos:
            yield None, line[pos:m.start()]
        kind = m.lastgroup
        if kind == "word":
            kind = "keyword" if m.group() in _KEYWORDS else None
        yield kind, m.group()
        pos = m.end()
    if pos < len(line):
        yield None, line[pos:]

def _pygments_lines(text, filename):
    """Lines of (kind, text) tokens from Pygments, or None if it cannot be used."""
    try:
        from pygments.lexers import get_lexer_for_filename, PythonLexer
        from pygments.token import Token
        from pygments.util import ClassNotFound
    except ImportError:
        return None
    try:
        lexer = get_lexer_for_filename(filename or "x.py", stripnl=False, ensurenl=False)
    except ClassNotFound:
        return None
    kinds = ((Token.Comment, "comment"), (Token.Literal.String, "string"), (Token.Literal.Number, "number"),
             (Token.Keyword, "keyword"), (Token.Operator.Word, "keyword"), (Token.Name.Builtin, "builtin"))
    lines = [[]]
    for tt, value in lexer.get_tokens(text):
        kind = next((k for t, k in kinds if tt in t), None)
        parts = value.split("\n")
        for i, part in enumerate(parts):
            if i:
                lines.append([])
            if part:
                lines[-1].append((kind, part))
    return lines

def color_lines(code_lines, filename=None, focus=None):
    """Each line of code as HTML with colored tokens. `focus` is a regular
    expression; the names it matches get the focus color."""
    tokens = _pygments_lines("\n".join(code_lines), filename)
    if tokens is None or len(tokens) != len(code_lines):
        tokens = [list(_simple_tokens(l)) for l in code_lines]
    focus_re = re.compile(focus) if focus else None
    out = []
    for line in tokens:
        parts = []
        for kind, value in line:
            if focus_re and kind in (None, "builtin"):
                pos = 0
                for m in focus_re.finditer(value):
                    parts.append(_span(kind, value[pos:m.start()]))
                    parts.append(_span("focus", m.group()))
                    pos = m.end()
                parts.append(_span(kind, value[pos:]))
            else:
                parts.append(_span(kind, value))
        out.append("".join(parts))
    return out

def _span(kind, value):
    if not value:
        return ""
    text = html.escape(value, quote=False)
    if kind == "focus":
        return '<span style="color:%s;font-weight:bold">%s</span>' % (COLORS[kind], text)
    return '<span style="color:%s">%s</span>' % (COLORS[kind], text) if kind else text

# ---------------------------------------------------------------- things on the picture

class Thing:
    """A box or an area. Positions are filled in when the picture is saved."""
    def __init__(self, id, label, style, w, h, parent=None):
        self.id, self.label, self.style, self.w, self.h = id, label, style, w, h
        self.parent, self.children, self.direction = parent, [], "row"
        self.x = self.y = 0          # relative to the parent
        self.ax = self.ay = 0        # on the canvas
        self.row = 0
        self.band = self.bands = 0   # the row inside its area this thing sits in; the row an area is filling
        self.rows = {}               # key (line number, file path, ...) -> height of that row inside the box
        self.about, self.notes = None, []   # a note about a box sits under it, in the box's own slot

    @property
    def slot_w(self):
        return max([self.w] + [n.w for n in self.notes])

    @property
    def slot_h(self):
        return self.h + sum(NOTE_GAP + n.h for n in self.notes)

    def place_notes(self):
        y = self.y + self.h
        for n in self.notes:
            n.x, n.y = self.x, y + NOTE_GAP
            y = n.y + n.h

    def line(self, key):
        """One row of this box as the end of an arrow: a line number of a code box,
        a path of a file tree, or a key of an aligned box."""
        k = key.strip("/") if isinstance(key, str) else key
        if k not in self.rows:
            raise ValueError("%r is not a row of %s; rows are: %s" % (key, self.id, ", ".join(map(str, self.rows))))
        return Anchor(self, *self.rows[k])

    @property
    def rect(self):
        return self.ax, self.ay, self.ax + self.w, self.ay + self.h

class Anchor:
    """One row of a box, as the end of an arrow. Made by box.line(...)."""
    def __init__(self, thing, dy, x1, x2):
        self.thing, self.dy, self.x1, self.x2 = thing, dy, x1, x2   # height of the row; where its text starts and ends

class Picture:
    def __init__(self, title, subtitle="", root="."):
        """`root` is the folder that `file=` paths in code boxes are relative to."""
        self.title, self.subtitle, self.root = title, subtitle, root
        self.things, self.top, self.arrows, self._ids = [], [], [], set()
        self._row, self._used = 0, set()

    # -- boxes: code box, plain box, class box, area

    def code(self, title, role="", file=None, lines=None, text=None, inside=None,
             focus=None, mark=(), numbers=True, fill="#ffffff", width=None, removed=(), added=()):
        """A box that shows code under a title and a one-line role.

        file, lines   read lines (first, last), counted from 1, from a file under root
        text          or give the code yourself (a string)
        focus         regular expression; matching names are shown in the focus color
        mark          line numbers to point at: orange background, "look here"
        removed       line numbers that a step takes away: red and struck through
        added         line numbers that a step adds: green
                      (with text=, lines count from 1; put the old lines above the new ones)
        numbers       show line numbers (only when the code comes from a file)
        """
        first = 1
        if text is None:
            if not file:
                raise ValueError("code() needs file= or text=")
            with open(os.path.join(self.root, file), encoding="utf-8") as f:
                all_lines = f.read().split("\n")
            first, last = lines or (1, len(all_lines))
            code = all_lines[first - 1:last]
            if not code:
                raise ValueError("%s has no lines %s to %s" % (file, first, last))
            where = "%s:%d-%d" % (file, first, last)
        else:
            code = textwrap.dedent(text).strip("\n").split("\n")
            where, numbers = file or "", False
        indent = min((len(l) - len(l.lstrip()) for l in code if l.strip()), default=0)
        code = [l[indent:].rstrip().expandtabs(4) for l in code]
        colored = color_lines(code, file, focus)
        rows, gutter = [], 6 if numbers else 0
        for i, (plain, rich) in enumerate(zip(code, colored)):
            n = first + i
            num = '<span style="color:#afb8c1">%4d  </span>' % n if numbers else ""
            bg = ""
            for status, numbers_of in (("look", mark), ("removed", removed), ("added", added)):
                if n in numbers_of:
                    bg = "background:%s;%s" % (STATUS[status][1], "text-decoration:line-through;" if status == "removed" else "")
                    self._used.add(status)
            rows.append('<div style="height:%dpx;line-height:%dpx;white-space:pre;margin:0 1px;padding-left:7px;%s">%s%s</div>'
                        % (ROW_H, ROW_H, bg, num, rich))
        sub = " · ".join(x for x in (role, where) if x)
        label = (_head(title, sub, border=True) +
                 '<div style="font-family:%s;font-size:12px;padding-top:4px">%s</div>' % (MONO, "".join(rows)))
        w = max(max(len(l) for l in code) + gutter, 10) * CHAR_W + 28
        w = max(w, _text_w(title, 8.6), _text_w(sub, 6.4), width or 0)
        h = HEAD_H + len(code) * ROW_H + 12
        style = ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=0;overflow=hidden;"
                 "fillColor=%s;strokeColor=#343a40;" % fill)
        t = self._add(title, label, style, w, h, inside)
        g = 8 + gutter * CHAR_W
        t.rows = {first + i: (_row_y(i), g + (len(l) - len(l.lstrip())) * CHAR_W, g + len(l) * CHAR_W)
                  for i, l in enumerate(code)}
        return t

    def find(self, file, pattern, lines=None):
        """Find lines in a file. `pattern` is a regular expression with one group;
        the group is the key. Returns {key: (line number, line)} in file order,
        keeping the first line for each key. `lines=(first, last)` limits the search."""
        with open(os.path.join(self.root, file), encoding="utf-8") as f:
            all_lines = f.read().split("\n")
        first, last = lines or (1, len(all_lines))
        rx, found = re.compile(pattern), {}
        for n in range(first, min(last, len(all_lines)) + 1):
            m = rx.search(all_lines[n - 1])
            if m and m.group(1) not in found:
                found[m.group(1)] = (n, all_lines[n - 1].strip())
        return found

    def aligned(self, title, role="", keys=(), file=None, pattern=None, lines=None, rows=None,
                inside=None, focus=None, max_chars=88, fill="#ffffff"):
        """A code box with one row per key, in the order of `keys`, so that the
        same key sits on the same row in every aligned box. A key without a line
        leaves a hatched gap. Use it to put similar places side by side.

        file, pattern   take the real lines from a file, as find() does
        rows            or give {key: code line} yourself
        """
        if rows is None:
            if not (file and pattern):
                raise ValueError("aligned() needs file= and pattern=, or rows=")
            found = self.find(file, pattern, lines)
        else:
            found = {k: (None, v) for k, v in rows.items()}
        numbers = rows is None
        shown = [found.get(k) for k in keys]
        texts = [(t[1] if len(t[1]) <= max_chars else t[1][:max_chars - 1] + "…") if t else "" for t in shown]
        colored = color_lines(texts, file, focus)
        out = []
        for hit, rich in zip(shown, colored):
            if hit is None:
                out.append('<div style="height:%dpx;margin:0 1px;background:repeating-linear-gradient(-45deg,#ffffff 0 5px,'
                           '#dee2e6 5px 6px);background-color:#e9ecef"></div>' % ROW_H)
                continue
            num = '<span style="color:#afb8c1">%4d  </span>' % hit[0] if numbers else ""
            out.append('<div style="height:%dpx;line-height:%dpx;white-space:pre;padding-left:8px">%s%s</div>'
                       % (ROW_H, ROW_H, num, rich))
        have = sum(1 for h in shown if h)
        sub = " · ".join(x for x in (role, "%d of %d" % (have, len(shown)), file or "") if x)
        label = (_head(title, sub, border=True) +
                 '<div style="font-family:%s;font-size:12px;padding-top:4px">%s</div>' % (MONO, "".join(out)))
        w = max((max([len(t) for t in texts] or [0]) + (6 if numbers else 0)) * CHAR_W + 28,
                _text_w(title, 8.6), _text_w(sub, 6.4))
        h = HEAD_H + len(shown) * ROW_H + 12
        style = ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=0;overflow=hidden;"
                 "fillColor=%s;strokeColor=#343a40;" % fill)
        t = self._add(title, label, style, w, h, inside)
        g = 8 + (6 if numbers else 0) * CHAR_W
        t.rows = {k: (_row_y(i), g, g + len(texts[i]) * CHAR_W) for i, k in enumerate(keys)}
        return t

    def tree(self, title, role="", path=".", show=(), inside=None, focus=None, added=(), removed=(), fill="#ffffff"):
        """A file tree that shows only the folders and files you pick, enough to
        convey what the layout looks like. Under each folder, a gray line says how
        many real entries were left out.

        path    the folder the tree starts at, relative to root
        show    the paths to show, relative to `path`; end a folder with "/"
        focus   regular expression; matching names are shown in the focus color
        added   paths that do not exist yet (a proposal), shown in green
        removed paths that would go away, shown in red and struck through
        """
        base = os.path.join(self.root, path)
        nodes = {}                                   # path tuple -> is it a folder
        for item in list(show) + list(added) + list(removed):
            parts = tuple(x for x in item.strip("/").split("/") if x)
            for i in range(1, len(parts) + 1):
                nodes[parts[:i]] = nodes.get(parts[:i], False) or i < len(parts) or item.endswith("/")
        for parts in nodes:
            if os.path.isdir(os.path.join(base, *parts)):
                nodes[parts] = True
        norm = lambda items: {tuple(x for x in i.strip("/").split("/") if x) for i in items}
        new_set, gone_set = norm(added), norm(removed)
        focus_re = re.compile(focus) if focus else None

        def hidden(folder):
            """How many real entries of a folder are not shown."""
            full = os.path.join(base, *folder)
            if not os.path.isdir(full):
                return 0
            real = [n for n in os.listdir(full) if not n.startswith(".") and n != "__pycache__"]
            return sum(1 for n in real if folder + (n,) not in nodes)

        rows, row_of = [], {}                        # (plain text, html); path -> row number
        def walk(folder, prefix):
            kids = sorted((k for k in nodes if len(k) == len(folder) + 1 and k[:len(folder)] == folder),
                          key=lambda k: (not nodes[k], k[-1].lower()))
            more = hidden(folder)
            entries = [(k, None) for k in kids] + ([(None, more)] if more else [])
            for i, (k, n) in enumerate(entries):
                last = i == len(entries) - 1
                branch = prefix + ("└── " if last else "├── ")
                if k is None:
                    text = "… %d more" % n
                    rows.append((branch + text, '<span style="color:#afb8c1">%s%s</span>' % (branch, text)))
                    continue
                name = ("\U0001F4C1 " if nodes[k] else "") + k[-1] + ("/" if nodes[k] else "")
                style = "font-weight:bold;" if nodes[k] else ""
                if k in new_set:
                    style += "color:%s;" % STATUS["added"][0]
                    self._used.add("added")
                    name += "   (added)"
                elif k in gone_set:
                    style += "color:%s;text-decoration:line-through;" % STATUS["removed"][0]
                    self._used.add("removed")
                elif focus_re and focus_re.search(k[-1]):
                    style += "color:%s;font-weight:bold;" % COLORS["focus"]
                row_of["/".join(k)] = (len(rows), len(branch), len(branch + name) + (1 if nodes[k] else 0))
                rows.append((branch + name, '<span style="color:#afb8c1">%s</span><span style="%s">%s</span>'
                             % (branch, style, html.escape(name))))
                if nodes[k]:
                    walk(k, prefix + ("    " if last else "│   "))
        top = os.path.basename(os.path.normpath(base)) + "/"
        top = "\U0001F4C1 " + top
        rows.append((top, "<b>%s</b>" % html.escape(top)))
        walk((), "")
        body = "".join('<div style="height:%dpx;line-height:%dpx;white-space:pre;padding-left:10px">%s</div>'
                       % (ROW_H, ROW_H, r[1]) for r in rows)
        label = (_head(title, role, border=True) +
                 '<div style="font-family:%s;font-size:12px;padding-top:4px">%s</div>' % (MONO, body))
        w = max(max(len(r[0]) + 2 for r in rows) * CHAR_W + 32, _text_w(title, 8.6), _text_w(role, 6.4))
        h = HEAD_H + len(rows) * ROW_H + 12
        style = ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=0;overflow=hidden;"
                 "fillColor=%s;strokeColor=#343a40;" % fill)
        t = self._add(title, label, style, w, h, inside)
        t.rows = {k: (_row_y(i), 10 + a * CHAR_W, 10 + b * CHAR_W) for k, (i, a, b) in row_of.items()}
        return t

    def note(self, text, inside=None, color="#555555", about=None):
        """A free piece of text. Long lines wrap at NOTE_CHARS. With about=box the note
        sits right under that box and takes no room of its own in the row; otherwise it
        is placed like a box, in the order it was made."""
        parts = [w for l in text.split("\n") for w in (textwrap.wrap(l, NOTE_CHARS) or [""])]
        label = '<div style="padding:6px 8px;font-family:Helvetica;font-size:13px;color:%s">%s</div>' % (
            color, "<br>".join(html.escape(l) for l in parts))
        style = "text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;spacing=0;overflow=hidden;"
        if about is not None:
            inside = about.parent
        t = self._add(parts[0][:30], label, style, max(len(l) for l in parts) * 7 + 24, len(parts) * 18 + 14, inside)
        if about is not None:
            t.about, t.row, t.band = about, about.row, about.band
            about.notes.append(t)
        return t

    def box(self, title, role="", inside=None, fill="#ffffff", stereotype=None, width=None):
        """An object with a name and its role in one line, without code.
        `stereotype` adds a UML marker such as "interface" or "protocol".
        For a refactoring step, `role` can be a list: [removed("old role"), added("new role")]."""
        head = "«%s»<br>" % html.escape(stereotype) if stereotype else ""
        roles = [role] if isinstance(role, str) else list(role)
        roles = [r for r in roles if r]
        for r in roles:
            if getattr(r, "status", None):
                self._used.add(r.status)
        sub = "".join('<br><span style="color:#555;font-size:12px;%s">%s</span>' % (_diff_look(r), html.escape(r)) for r in roles)
        label = ('<div style="padding:8px 10px;font-family:Helvetica">%s<b style="font-size:14px">%s</b>%s</div>'
                 % (head, html.escape(title), sub))
        w = max([_text_w(title, 8.6), 120, width or 0] + [_text_w(r, 6.4) for r in roles])
        h = 36 + 18 * len(roles) + (18 if stereotype else 0)
        style = ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=0;overflow=hidden;"
                 "fillColor=%s;strokeColor=#343a40;" % fill)
        return self._add(title, label, style, w, h, inside)

    def cls(self, name, fields=(), methods=(), inside=None, stereotype=None, abstract=False, fill="#ffffff"):
        """A UML class box: name, fields, methods, with divider lines.
        Write members as UML text, such as "- handlers: dict" or "+ publish(event)".
        `stereotype` is for example "interface" or "protocol"; `abstract` sets the name in italics.
        For a refactoring step, wrap a member in `removed(...)` or `added(...)` to show the change as a diff."""
        title = html.escape(name)
        if abstract:
            title = "<i>%s</i>" % title
        head = ('<div style="padding:6px 10px;text-align:center;font-family:Helvetica">%s<b style="font-size:14px">%s</b></div>'
                % ('<span style="font-size:12px">«%s»</span><br>' % html.escape(stereotype) if stereotype else "", title))
        def part(members):
            for m in members:
                if getattr(m, "status", None):
                    self._used.add(m.status)
            rows = "".join('<div style="height:%dpx;line-height:%dpx;white-space:pre;%s">%s</div>'
                           % (ROW_H, ROW_H, _diff_look(m), html.escape(m)) for m in members)
            return ('<div style="border-top:1px solid #343a40;padding:4px 10px;min-height:8px;'
                    'font-family:Helvetica;font-size:12px">%s</div>' % rows)
        label = head + part(fields) + part(methods)
        longest = max([len(m) for m in list(fields) + list(methods)] or [0])
        w = max(longest * 6.1 + 26, _text_w(name, 8.6), _text_w(stereotype and stereotype + "  ", 6.6), 140)
        h = (32 + (15 if stereotype else 0) + 2 * 9 + max(len(fields) * ROW_H, 8) + max(len(methods) * ROW_H, 8) + 4)
        style = ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=0;overflow=hidden;"
                 "fillColor=%s;strokeColor=#343a40;" % fill)
        return self._add(name, label, style, w, h, inside)

    def area(self, name, note="", direction="row", inside=None):
        """A named container, such as a layer or a package. Make it once and put
        boxes in it with inside=. direction is "row" or "column"."""
        label = html.escape(name) + ("   (%s)" % html.escape(note) if note else "")
        style = ("swimlane;startSize=%d;fontSize=16;fontStyle=1;fillColor=#e9ecef;swimlaneFillColor=#f6f8fa;"
                 "strokeColor=#868e96;dashed=1;rounded=0;align=left;spacingLeft=12;html=1;" % AREA_HEAD)
        t = self._add(name, label, style, _text_w(label, 9.5), AREA_HEAD + 2 * AREA_PAD, inside)
        t.direction, t.is_area, t.min_w = direction, True, t.w
        return t

    def mark(self, things, status):
        """Color whole boxes: "added" or "removed" for a refactoring step, "look" to point
        at what the picture is about. A box that only partly changes stays as it is and
        shows removed and added lines inside. `things` is one box or a list. Arrows take status=."""
        line, fill = _status(status)
        for t in things if isinstance(things, (list, tuple)) else [things]:
            t.style = re.sub(r"fillColor=[^;]*;|strokeColor=[^;]*;", "", t.style)
            t.style += "fillColor=%s;strokeColor=%s;strokeWidth=3;%s" % (fill, line, "dashed=1;" if status == "removed" else "")
        self._used.add(status)

    def folder(self, name, inside=None, direction="row"):
        """A folder or package as an area. Put folders inside folders, and boxes inside
        the folder they live in."""
        return self.area("\U0001F4C1 " + name.rstrip("/") + "/", direction=direction, inside=inside)

    def file(self, name, inside=None, direction="row"):
        """A source file as an area. Put the boxes of everything that lives in that file inside it."""
        return self.area("\U0001F4C4 " + name, direction=direction, inside=inside)

    def new_row(self, inside=None):
        """Start a new row: the next areas and loose boxes go below the current ones.
        With inside=, the next boxes of that area go below the ones it already has."""
        if inside is None:
            self._row += 1
        else:
            inside.bands += 1

    # -- helper 4: arrow

    def arrow(self, source, target, label="", kind="uses", color=None, status=None):
        """An arrow from one box or area to another. An end can also be one row of
        a box: `box.line(34)` for a code line, `tree.line("app/events.py")` for a file.

        kind: uses (solid, open head), depends (dashed, open head), inherits (solid,
        hollow triangle), implements (dashed, hollow triangle), has (hollow diamond
        at the source), owns (filled diamond at the source), line (no head).
        """
        if kind not in ARROWS:
            raise ValueError("kind must be one of: " + ", ".join(ARROWS))
        if status:
            color = _status(status)[0]
            self._used.add(status)
        sa = (source.dy, source.x1, source.x2) if isinstance(source, Anchor) else None
        ta = (target.dy, target.x1, target.x2) if isinstance(target, Anchor) else None
        source = source.thing if isinstance(source, Anchor) else source
        target = target.thing if isinstance(target, Anchor) else target
        self.arrows.append({"s": source, "t": target, "label": label, "kind": kind, "color": color,
                            "bold": bool(status), "sa": sa, "ta": ta})

    # -- helper 5: save

    def save(self, path):
        """Lay everything out and write an uncompressed .drawio file."""
        routes = self._routes()
        self._hint_at_shape()
        mxfile = ET.Element("mxfile", host="codemap")
        self._diagram(mxfile, "map", self.title[:40] or "Map", routes)
        ET.indent(mxfile)
        with open(path, "w", encoding="utf-8") as f:
            f.write(ET.tostring(mxfile, encoding="unicode"))
        return path

    def _hint_at_shape(self):
        """A screen is about 16:9. Say so when the picture is much wider than that."""
        w = max((t.ax + t.w for t in self.top), default=0)
        h = max((t.ay + t.h for t in self.top), default=0)
        self.size = (w, h)
        if h and w / h > 2.5:
            print("%s: the picture is %d x %d, %.1f times as wide as high. A screen is about 16:9. "
                  "Start new rows with p.new_row(), or p.new_row(inside=area) inside an area."
                  % (self.title, w, h, w / h), file=sys.stderr)

    def _routes(self):
        lanes = self._layout({})
        routes = self._route()
        need = {}
        for r in routes:
            if r["lane"] is not None:
                need[r["row"]] = need.get(r["row"], 0) + 1
        if need != lanes:
            self._layout(need)
            routes = self._route()
        return routes

    def _diagram(self, mxfile, page_id, page_name, routes):
        diagram = ET.SubElement(mxfile, "diagram", id=page_id, name=page_name)
        model = ET.SubElement(diagram, "mxGraphModel", dx="1600", dy="900", grid="1", gridSize="10", guides="1",
                              tooltips="1", connect="1", arrows="1", fold="1", page="0", pageScale="1",
                              math="0", shadow="0")
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", id="0")
        ET.SubElement(root, "mxCell", id="1", parent="0")
        head = '<b style="font-size:24px">%s</b>' % html.escape(self.title)
        if self.subtitle:
            head += '<br><span style="color:#555;font-size:14px">%s</span>' % html.escape(self.subtitle)
        if self._used:
            head += '<br><span style="font-size:13px">%s</span>' % " &nbsp; ".join(
                '<span style="color:%s">&#9632; %s</span>' % (STATUS[k][0], words) for k, words in LEGEND if k in self._used)
        _cell(root, "title", head, "text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;",
              40, 20, max(600, _text_w(self.subtitle, 7.5), _text_w(self.title, 14)), 90)
        for t in self.things:
            _cell(root, t.id, t.label, t.style, t.x, t.y, t.w, t.h, parent=t.parent.id if t.parent else "1")
        for i, r in enumerate(routes):
            a = r["arrow"]
            style = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeWidth=1.5;fontSize=12;"
                     "labelBackgroundColor=#ffffff;" + ARROWS[a["kind"]] +
                     "exitX=%.3f;exitY=%.3f;exitDx=0;exitDy=0;entryX=%.3f;entryY=%.3f;entryDx=0;entryDy=0;" % r["ports"])
            if a["color"]:
                style += "strokeColor=%s;fontColor=%s;" % (a["color"], a["color"])
            if a.get("bold"):
                style += "strokeWidth=3;"
            if a["sa"] is not None and "startArrow" not in style:
                style += "startArrow=oval;startFill=1;startSize=6;"
            if a["sa"] is not None:
                style += "exitPerimeter=0;"
            if a["ta"] is not None:
                style += "entryPerimeter=0;"
            e = ET.SubElement(root, "mxCell", id="arrow-%d" % (i + 1), value=a["label"], style=style, edge="1",
                              parent="1", source=a["s"].id, target=a["t"].id)
            g = ET.SubElement(e, "mxGeometry", relative="1")
            g.set("as", "geometry")
            if r["points"]:
                arr = ET.SubElement(g, "Array")
                arr.set("as", "points")
                for x, y in r["points"]:
                    ET.SubElement(arr, "mxPoint", x="%d" % x, y="%d" % y)

    # -- inside

    def _add(self, name, label, style, w, h, inside):
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "box"
        id, n = base, 2
        while id in self._ids:
            id, n = "%s-%d" % (base, n), n + 1
        self._ids.add(id)
        t = Thing(id, label, style, round(w), round(h), inside)
        t.is_area = False
        if "swimlane" not in style:
            t.label = '<div style="width:%dpx;box-sizing:border-box">%s</div>' % (t.w, label)
        if inside is not None:
            if not getattr(inside, "is_area", False):
                raise ValueError("inside= must be an area")
            inside.children.append(t)
            t.row, t.band = inside.row, inside.bands
        else:
            t.row = self._row
            self.top.append(t)
        self.things.append(t)
        return t

    def _size(self, t, lanes):
        if not t.is_area:
            return
        for c in t.children:
            self._size(c, lanes)
        x = y = top = AREA_PAD               # top: where the current row of a row area starts
        wide = high = 0
        flow = [c for c in t.children if c.about is None]
        for i, c in enumerate(flow):
            nxt = flow[i + 1] if i + 1 < len(flow) else None
            gap = FOLDER_GAP if nxt is not None and (c.is_area or nxt.is_area) else GAP   # room for arrows between folders
            if t.direction == "column":
                c.x, c.y = AREA_PAD, AREA_HEAD + y
                y += c.slot_h + GAP
                wide, high = max(wide, c.slot_w), y - GAP
            else:
                if i and c.band != flow[i - 1].band:
                    top = high + ROW_GAP + lanes.get((t, flow[i - 1].band), 0) * LANE_H
                    x = AREA_PAD
                c.x, c.y = x, AREA_HEAD + top
                x += c.slot_w + gap
                wide, high = max(wide, x - gap - AREA_PAD), max(high, top + c.slot_h)
            c.place_notes()
        t.w = max(t.min_w, wide + 2 * AREA_PAD + (30 if t.direction == "column" else 0))
        t.h = AREA_HEAD + high + AREA_PAD + (0 if t.direction == "column" else 0)
        if not t.children:
            t.h = AREA_HEAD + 60

    def _place(self, t, ox, oy):
        t.ax, t.ay = ox + t.x, oy + t.y
        for c in t.children:
            c.row = t.row
            self._place(c, t.ax, t.ay)

    def _layout(self, lanes):
        """Place rows top to bottom; `lanes` says how many arrow lanes run under each row."""
        for t in self.top:
            self._size(t, lanes)
        y = 120
        for row in sorted({t.row for t in self.top}):
            x, tall = 40, 0
            for t in [t for t in self.top if t.row == row and t.about is None]:
                t.x, t.y = x, y
                t.place_notes()
                for placed in [t] + t.notes:
                    self._place(placed, 0, 0)
                x += t.slot_w + 60
                tall = max(tall, t.slot_h)
            y += tall + ROW_GAP + lanes.get((None, row), 0) * LANE_H
        return lanes

    def _leaves(self):
        return [t for t in self.things if not t.children]

    def _blocked(self, a, b):
        """Is another box in the space between a and b?"""
        ax1, ay1, ax2, ay2 = a.rect
        bx1, by1, bx2, by2 = b.rect
        x1, y1, x2, y2 = min(ax1, bx1), min(ay1, by1), max(ax2, bx2), max(ay2, by2)
        skip = {a, b}
        for t in (a, b):
            while t.parent is not None:
                t = t.parent
                skip.add(t)
        for t in self._leaves():
            if t in skip or t.parent in (a, b):
                continue
            tx1, ty1, tx2, ty2 = t.rect
            if tx1 < x2 and tx2 > x1 and ty1 < y2 and ty2 > y1:
                return True
        return False

    def _corridor(self, s, t):
        """An upright path for an arrow between two boxes that cannot be joined directly:
        between the two folders they sit in, or along the right side when they share a column.
        Returns (sides, low x, high x or None, key), or None when the way to it is not free."""
        def outer(a, b):                 # the largest container of a that does not also hold b
            holds_b, x = set(), b
            while x is not None:
                holds_b.add(x)
                x = x.parent
            while a.parent is not None and a.parent not in holds_b:
                a = a.parent
            return a
        def free(y, x1, x2):             # no other box on the level stretch at height y
            for o in self._leaves():
                if o in (s, t):
                    continue
                ox1, oy1, ox2, oy2 = o.rect
                if ox1 < x2 and ox2 > x1 and oy1 <= y <= oy2:
                    return False
            return True
        A, B = outer(s, t), outer(t, s)
        ax1, _, ax2, _ = A.rect
        bx1, _, bx2, _ = B.rect
        sy, ty = s.ay + s.h / 2, t.ay + t.h / 2
        if bx1 - ax2 >= 16:
            if free(sy, s.rect[2], bx1) and free(ty, ax2, t.rect[0]):
                return ("right", "left"), ax2, bx1, (A.id, B.id)
        elif ax1 - bx2 >= 16:
            if free(sy, bx2, s.rect[0]) and free(ty, t.rect[2], ax1):
                return ("left", "right"), bx2, ax1, (B.id, A.id)
        elif s.parent is t.parent and s.parent is not None and s.parent.direction == "column":
            return ("right", "right"), max(s.rect[2], t.rect[2]), None, ("beside", s.parent.id)
        return None

    def _gap(self, s, t):
        """The gap a lane arrow between s and t runs through, as (area or None, row in it),
        and whether t sits in a lower row (1), a higher row (-1) or the same row (0)."""
        def path(x):                     # from the outermost area down to x
            out = []
            while x is not None:
                out.append(x)
                x = x.parent
            return out[::-1]
        ps, pt = path(s), path(t)
        i = 0
        while i < min(len(ps), len(pt)) and ps[i] is pt[i]:
            i += 1
        if i < min(len(ps), len(pt)):
            holder = ps[i - 1] if i else None
            if holder is None:
                a, b = ps[i].row, pt[i].row
            elif holder.direction == "column":
                a = b = 0
            else:
                a, b = ps[i].band, pt[i].band
            if a != b:
                return (holder, min(a, b)), (1 if a < b else -1)
            if holder is not None and a < holder.bands:
                return (holder, a), 0        # side by side, with more rows below: the lane stays under their row
        return (None, s.row), 0

    def _route(self):
        """Choose a side of each box for every arrow, spread the arrows along that
        side, and send arrows that would cross other boxes through a lane of
        their own below the row."""
        plans = []
        for a in self.arrows:
            s, t = a["s"], a["t"]
            sx1, sy1, sx2, sy2 = s.rect
            tx1, ty1, tx2, ty2 = t.rect
            lane = corridor = None
            if a["sa"] is not None or a["ta"] is not None:
                # an end on a row touches the end of that row's text and leaves the box to the right,
                # through the empty rest of the row; draw.io routes the rest
                sides = ("right" if a["sa"] is not None else _facing(s, t, True),
                         "right" if a["ta"] is not None else _facing(t, s, True))
                plans.append({"arrow": a, "sides": sides, "lane": None, "row": (None, s.row), "dir": 0})
                continue
            room = len(a["label"]) * 6.6 + 24 if a["label"] else 0   # a label needs this much space between boxes
            row, direction = self._gap(s, t)
            if direction:
                # between rows: through a lane in the gap under the upper row
                sides, lane = (("bottom", "top") if direction > 0 else ("top", "bottom")), True
            elif tx1 >= sx2 and not self._blocked(s, t) and tx1 - sx2 >= room:
                sides = ("right", "left")
            elif sx1 >= tx2 and not self._blocked(s, t) and sx1 - tx2 >= room:
                sides = ("left", "right")
            elif ty1 >= sy2 and not self._blocked(s, t):
                sides = ("bottom", "top")
            elif sy1 >= ty2 and not self._blocked(s, t):
                sides = ("top", "bottom")
            else:
                corridor = self._corridor(s, t)
                if corridor and corridor[2] is not None and corridor[2] - corridor[1] < room:
                    corridor = None      # the label would not fit between the two, so take a lane
                if corridor:
                    sides = corridor[0]
                else:
                    sides, lane = ("bottom", "bottom"), True
            plans.append({"arrow": a, "sides": sides, "lane": lane, "row": row, "dir": direction, "corridor": corridor})
        # spread the arrows that share a side of a box, ordered by where the other end is
        slots = {}
        for p in plans:
            a = p["arrow"]
            for end, other, side, dy in ((a["s"], a["t"], p["sides"][0], a["sa"]), (a["t"], a["s"], p["sides"][1], a["ta"])):
                if dy is None:
                    slots.setdefault((end.id, side), []).append((p, end, other))
        frac, swappable = {}, []
        for (bid, side), users in slots.items():
            horiz = side in ("top", "bottom")
            users.sort(key=lambda u: (u[2].ax + u[2].w / 2) if horiz else (u[2].ay + u[2].h / 2))
            end = users[0][1]
            lo, size = (end.ax, end.w) if horiz else (end.ay, end.h)
            # An arrow to a box that sits right above or below goes straight: both ends take the
            # middle of the stretch the two boxes share. The other arrows spread out around it,
            # in the order of where they come from, so that none has to cross it.
            pinned = {}
            for i, (p, _, other) in enumerate(users):
                if horiz and p["sides"] in (("top", "bottom"), ("bottom", "top")) and not p.get("corridor"):
                    a, b = max(end.ax, other.ax) + 12, min(end.ax + end.w, other.ax + other.w) - 12
                    if b - a >= 60:                      # a short shared stretch is no reason to go straight
                        pinned[i] = (a + b) / 2
            last = None
            for i in sorted(pinned):                     # keep straight arrows apart from each other
                if last is not None and pinned[i] < last + 20:
                    pinned[i] = last + 20
                last = pinned[i]
            def spread(pinned):
                place, i = {}, 0
                while i < len(users):
                    if i in pinned:
                        place[i] = pinned[i]
                        i += 1
                        continue
                    j = i
                    while j < len(users) and j not in pinned:
                        j += 1
                    left = pinned[i - 1] if i - 1 in pinned else lo
                    right = pinned[j] if j in pinned else lo + size
                    need = 24 * (j - i)
                    if pinned and right - left < need + 24:
                        return None                      # no room next to a straight arrow
                    if i - 1 in pinned and right - left - 40 >= need:
                        left += 40                       # keep clear of the straight arrow and its label
                    if j in pinned and right - left - 40 >= need:
                        right -= 40
                    for k in range(i, j):                # the free arrows between two fixed places
                        place[k] = left + (right - left) * (k - i + 1) / (j - i + 1)
                    i = j
                return place
            place = spread(pinned)
            if place is None:
                place, pinned = spread({}), {}
            for i, (p, end, other) in enumerate(users):
                frac[(id(p), end.id, side)] = min(max((place[i] - lo) / size, 0.04), 0.96)
            if horiz:
                free = [(id(p), end.id, side) for i, (p, end, other) in enumerate(users) if i not in pinned]
                if len(free) > 1:
                    swappable.append(free)
        def port(p, end, side, row=None):
            if row is not None:      # the arrow touches the text of that row, not the edge of the box
                dy, x1, x2 = row
                return ((x2 + 8) / end.w, dy / end.h)
            f = frac[(id(p), end.id, side)]
            return {"left": (0, f), "right": (1, f), "top": (f, 0), "bottom": (f, 1)}[side]
        # Two arrows that leave a box side by side may still cross further on. Try them the
        # other way round and keep whatever leaves fewer crossings in the gaps between the rows.
        def crossings_now():
            gaps = {}
            for p in plans:
                a = p["arrow"]
                if p["lane"] and a["sa"] is None and a["ta"] is None:
                    ex = port(p, a["s"], p["sides"][0])[0]
                    nx = port(p, a["t"], p["sides"][1])[0]
                    p["xs"] = (a["s"].ax + ex * a["s"].w, a["t"].ax + nx * a["t"].w)
                    gaps.setdefault(p["row"], []).append(p)
            return sum(_fewest_crossings(users)[1] for users in gaps.values())
        best = crossings_now() if swappable else 0
        for _ in range(3):
            if not best:
                break
            for free in swappable:
                for i in range(len(free) - 1):
                    a, b = free[i], free[i + 1]
                    frac[a], frac[b] = frac[b], frac[a]
                    now = crossings_now()
                    if now < best:
                        best = now
                        free[i], free[i + 1] = b, a
                    else:
                        frac[a], frac[b] = frac[b], frac[a]
        out = {}
        for p in plans:
            a = p["arrow"]
            ex, ey = port(p, a["s"], p["sides"][0], a["sa"])
            nx, ny = port(p, a["t"], p["sides"][1], a["ta"])
            p["ports"], p["points"] = (ex, ey, nx, ny), []
            p["xs"] = (a["s"].ax + ex * a["s"].w, a["t"].ax + nx * a["t"].w)
            for end, row in ((a["s"], a["sa"]), (a["t"], a["ta"])):
                if row is not None:              # step out of the box, each arrow a little further
                    k = out[end.id] = out.get(end.id, -1) + 1
                    p["points"].append((end.ax + end.w + 14 + 10 * k, end.ay + row[0]))
        # arrows that share an upright corridor between two folders each get a place of their own in it
        shared = {}
        for p in plans:
            if p.get("corridor"):
                shared.setdefault(p["corridor"][3], []).append(p)
        for users in shared.values():
            ys = lambda p: (p["arrow"]["s"].ay + p["ports"][1] * p["arrow"]["s"].h,
                            p["arrow"]["t"].ay + p["ports"][3] * p["arrow"]["t"].h)
            users.sort(key=lambda p: min(ys(p)))
            for k, p in enumerate(users):
                _, lo, hi, _ = p["corridor"]
                x = lo + (hi - lo) * (k + 1) / (len(users) + 1) if hi is not None else lo + 12 + 10 * k
                p["points"] = [(x, ys(p)[0]), (x, ys(p)[1])]
        # every lane arrow in a gap gets a height of its own; short spans run closest to the row
        gaps = {}
        for p in plans:
            s, t = p["arrow"]["s"], p["arrow"]["t"]
            sx = p["xs"][0]
            if p["lane"] and p["dir"] and abs(sx - p["xs"][1]) < 60 and t.ax + 12 <= sx <= t.ax + t.w - 12:
                ex, ey, nx, ny = p["ports"]          # nearly above each other: one straight line
                p["ports"], p["lane"] = (ex, ey, (sx - t.ax) / t.w, ny), None
                continue
            if p["lane"]:
                gaps.setdefault(p["row"], []).append(p)
            else:
                p["lane"] = None
        for row, users in gaps.items():
            holder, n = row
            bottom = (max(x.ay + x.h for x in self.top if x.row == n) if holder is None
                      else max(x.ay + x.h for x in holder.children if x.band == n))
            users.sort(key=lambda p: abs(p["xs"][0] - p["xs"][1]))
            users = _fewest_crossings(users)[0]
            for k, p in enumerate(users):
                y = bottom + 34 + k * LANE_H
                p["lane"], p["points"] = k, [(p["xs"][0], y), (p["xs"][1], y)]
        return plans

def _fewest_crossings(users):
    """Order the arrows of one gap, top lane first, so that as few as possible cross.
    Returns the order and the number of crossings that are left.
    An arrow runs level in its lane. From there it reaches the upper row at some x and the
    lower row at some x (an arrow between two boxes of the same row reaches the upper row
    twice). Two arrows cross when an upright part of one meets the level part of the
    other, and which of the two has the higher lane decides that."""
    def shape(p):                        # (x of the parts going up, x of the parts going down, left, right)
        a, (x1, x2) = p["arrow"], p["xs"]
        if not p["dir"]:
            ups, downs = (x1, x2), ()
        elif p["dir"] > 0:
            ups, downs = (x1,), (x2,)
        else:
            ups, downs = (x2,), (x1,)
        return ups, downs, min(x1, x2) + 1, max(x1, x2) - 1
    shapes = {id(p): shape(p) for p in users}
    def crossings(order):
        n = 0
        for i, high in enumerate(order):
            _, h_downs, h_left, h_right = shapes[id(high)]
            for low in order[i + 1:]:
                l_ups, _, l_left, l_right = shapes[id(low)]
                n += sum(h_left < x < h_right for x in l_ups) + sum(l_left < x < l_right for x in h_downs)
        return n
    users = list(users)
    if len(users) < 2 or crossings(users) == 0:
        return users, 0
    if len(users) > 7:
        return users, crossings(users)
    best = min(itertools.permutations(users), key=crossings)      # the first best keeps short spans near the row
    return list(best), crossings(best)

def _row_y(i):
    """Height of the middle of row i inside a box with a head and rows."""
    return HEAD_H + 4 + i * ROW_H + ROW_H / 2 + 4      # the text sits a little below the middle of its row

def _facing(me, other, from_right_edge):
    """The side of `me` that an arrow to `other` should use. With from_right_edge,
    the arrow comes from just right of `other` (it left that box through a row)."""
    mx1, my1, mx2, my2 = me.rect
    ox1, oy1, ox2, oy2 = other.rect
    if from_right_edge:
        x = ox2 + 14
        if x <= mx1:
            return "left"
        if x >= mx2:
            return "right"
        return "top" if oy1 < my1 else "bottom"
    if ox1 >= mx2 or ox2 <= mx1:
        return "right" if ox1 + ox2 >= mx1 + mx2 else "left"
    return "bottom" if oy1 >= my1 else "top"

def _head(title, sub, border=False):
    return ('<div style="height:%dpx;padding:6px 8px;box-sizing:border-box;font-family:Helvetica;%s">'
            '<b style="font-size:14px">%s</b><br><span style="color:#555;font-size:12px">%s</span></div>'
            % (HEAD_H, "border-bottom:1px solid #ced4da;" if border else "", html.escape(title), html.escape(sub)))

def _text_w(text, per_char):
    return len(text or "") * per_char + 28

def _cell(root, id, label, style, x, y, w, h, parent="1"):
    c = ET.SubElement(root, "mxCell", id=id, value=label, style=style, vertex="1", parent=parent)
    g = ET.SubElement(c, "mxGeometry", x="%d" % x, y="%d" % y, width="%d" % w, height="%d" % h)
    g.set("as", "geometry")
    return c

# ---------------------------------------------------------------- sequence

class Sequence:
    """A sequence diagram: who calls whom, in order, top to bottom.

        s = Sequence("An event gets saved", root=".")
        agent = s.actor("Agent")
        bus = s.actor("SimpleEventBus", "application")
        s.call(agent, bus, "publish(event)")
        s.code("what publish does", file="app/event_bus.py", lines=(31, 34))
        s.reply(bus, agent)
        s.save("saved.drawio")

    Steps are numbered in the order they are made. Code and notes sit in a
    column on the right and carry the number of the step they belong to.
    """
    STEP, HEAD = 44, 50

    def __init__(self, title, subtitle="", root=".", numbered=True):
        self.title, self.subtitle, self.numbered = title, subtitle, numbered
        self._pic = Picture("", root=root)     # builds code boxes and notes for us
        self.actors, self.steps, self.asides = [], [], []
        self._t, self._n = self.HEAD + 40, 0

    def actor(self, name, role=""):
        """Someone who takes part: an object, a module, a person. Left to right in the order made."""
        a = {"name": name, "role": role, "id": "actor-%d" % (len(self.actors) + 1), "i": len(self.actors),
             "w": max(_text_w(name, 8.6), _text_w(role, 6.4), 130)}
        self.actors.append(a)
        return a

    def _label(self, text):
        self._n += 1
        return ("%d. %s" % (self._n, text)) if self.numbered and text else text

    def call(self, source, target, label=""):
        """source calls target (solid line, filled arrowhead). Same actor twice: a call to itself."""
        kind = "self" if source is target else "call"
        self.steps.append({"s": source, "t": target, "label": self._label(label), "kind": kind, "y": self._t})
        self._t += self.STEP + (16 if kind == "self" else 0)

    def reply(self, source, target, label=""):
        """source answers target (dashed line, open arrowhead). Not numbered."""
        self.steps.append({"s": source, "t": target, "label": label, "kind": "reply", "y": self._t})
        self._t += self.STEP

    def code(self, title, role="", file=None, lines=None, text=None, focus=None, mark=()):
        """Real code behind the step just made. Shown at the right, marked with the step's number."""
        box = self._pic.code(self._tag(title), role, file=file, lines=lines, text=text, focus=focus, mark=mark)
        self.asides.append({"box": box, "y": self._t - self.STEP})

    def note(self, text):
        """A remark about the step just made. Shown at the right, marked with the step's number."""
        self.asides.append({"box": self._pic.note(self._tag(text)), "y": self._t - self.STEP})

    def _tag(self, text):
        return "%d · %s" % (self._n, text) if self.numbered and self._n else text

    def save(self, path):
        # room between neighbors: enough for the longest label that runs between them
        n = len(self.actors)
        gaps = [max(190, (self.actors[i]["w"] + self.actors[i + 1]["w"]) / 2 + 40) for i in range(n - 1)]
        for st in self.steps:
            i, j = sorted((st["s"]["i"], st["t"]["i"]))
            if j - i == 1:
                gaps[i] = max(gaps[i], len(st["label"]) * 6.6 + 50)
            elif j == i and i < n - 1:
                gaps[i] = max(gaps[i], len(st["label"]) * 6.6 + 90 + self.actors[i + 1]["w"] / 2)
        x = 40 + self.actors[0]["w"] / 2
        for i, a in enumerate(self.actors):
            a["cx"] = x
            if i < n - 1:
                x += gaps[i]
        height = self._t + 20
        last_self = max([len(st["label"]) * 6.6 + 60 for st in self.steps
                         if st["kind"] == "self" and st["s"]["i"] == n - 1] or [0])
        aside_x = self.actors[-1]["cx"] + max(self.actors[-1]["w"] / 2, last_self) + 70
        top = 110

        mxfile = ET.Element("mxfile", host="codemap")
        diagram = ET.SubElement(mxfile, "diagram", id="sequence", name=self.title[:40] or "Sequence")
        model = ET.SubElement(diagram, "mxGraphModel", dx="1600", dy="900", grid="1", gridSize="10", guides="1",
                              tooltips="1", connect="1", arrows="1", fold="1", page="0", pageScale="1",
                              math="0", shadow="0")
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", id="0")
        ET.SubElement(root, "mxCell", id="1", parent="0")
        head = '<b style="font-size:24px">%s</b>' % html.escape(self.title)
        if self.subtitle:
            head += '<br><span style="color:#555;font-size:14px">%s</span>' % html.escape(self.subtitle)
        _cell(root, "title", head, "text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;",
              40, 30, max(600, _text_w(self.subtitle, 7.5), _text_w(self.title, 14)), 70)
        for a in self.actors:
            label = "<b>%s</b>" % html.escape(a["name"])
            if a["role"]:
                label += '<br><span style="color:#555;font-size:11px">%s</span>' % html.escape(a["role"])
            _cell(root, a["id"], label,
                  "shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=1;dropTarget=0;"
                  "collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;size=%d;"
                  "fillColor=#ffffff;strokeColor=#343a40;" % self.HEAD,
                  a["cx"] - a["w"] / 2, top, a["w"], height)

        def edge(id, label, style, s, t, y1, y2, points=()):
            style += ("exitX=0.5;exitY=%.4f;exitDx=0;exitDy=0;exitPerimeter=0;"
                      "entryX=0.5;entryY=%.4f;entryDx=0;entryDy=0;entryPerimeter=0;" % (y1 / height, y2 / height))
            e = ET.SubElement(root, "mxCell", id=id, value=label, style=style, edge="1", parent="1",
                              source=s["id"], target=t["id"])
            g = ET.SubElement(e, "mxGeometry", relative="1")
            g.set("as", "geometry")
            if points:
                arr = ET.SubElement(g, "Array")
                arr.set("as", "points")
                for px, py in points:
                    ET.SubElement(arr, "mxPoint", x="%d" % px, y="%d" % py)

        base = "html=1;rounded=0;curved=0;fontSize=12;labelBackgroundColor=#ffffff;strokeWidth=1.5;"
        for k, st in enumerate(self.steps, 1):
            y = st["y"]
            if st["kind"] == "self":
                cx = st["s"]["cx"]
                edge("step-%d" % k, st["label"], base + "endArrow=block;endFill=1;align=left;spacingLeft=6;"
                     "edgeStyle=orthogonalEdgeStyle;", st["s"], st["t"], y, y + 22,
                     [(cx + 36, top + y), (cx + 36, top + y + 22)])
            elif st["kind"] == "reply":
                edge("step-%d" % k, st["label"], base + "dashed=1;endArrow=open;endSize=9;verticalAlign=bottom;",
                     st["s"], st["t"], y, y)
            else:
                edge("step-%d" % k, st["label"], base + "endArrow=block;endFill=1;verticalAlign=bottom;",
                     st["s"], st["t"], y, y)
        cursor = top + self.HEAD + 10
        for k, a in enumerate(self.asides, 1):
            b = a["box"]
            by = max(top + a["y"] - 16, cursor)
            cursor = by + b.h + 24
            _cell(root, "aside-%d" % k, b.label, b.style, aside_x, by, b.w, b.h)
        ET.indent(mxfile)
        with open(path, "w", encoding="utf-8") as f:
            f.write(ET.tostring(mxfile, encoding="unicode"))
        return path


# ---------------------------------------------------------------- several pages

class Book:
    """Several pictures in one file, one per page, shown as tabs in the editor.
    Use it for the steps of a refactoring: "Today", one page per small step, "Target".

        book = Book(root=".")
        today = book.page("Today", "six places name the events")      # a Picture
        ...
        step = book.page("Step 1: bus delivers to base-class handlers")
        step.mark(new_class, "added")
        book.save("plan.drawio")

    Make the same boxes in the same order on every page, so they keep their
    place and their ids from page to page.
    """
    def __init__(self, root="."):
        self.root, self.pages = root, []

    def page(self, title, subtitle=""):
        p = Picture(title, subtitle, root=self.root)
        self.pages.append(p)
        return p

    def save(self, path):
        mxfile = ET.Element("mxfile", host="codemap")
        for i, p in enumerate(self.pages, 1):
            routes = p._routes()
            p._hint_at_shape()
            p._diagram(mxfile, "page-%d" % i, p.title[:40], routes)
        ET.indent(mxfile)
        with open(path, "w", encoding="utf-8") as f:
            f.write(ET.tostring(mxfile, encoding="unicode"))
        return path
