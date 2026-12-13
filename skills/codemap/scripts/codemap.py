#!/usr/bin/env python3
"""codemap: talk about code through a picture.

An agent writes a draw.io picture, a person edits it in the draw.io editor in
their browser, and the agent reads back what the person changed.
Every save, by either side, becomes a new numbered version that is never
overwritten.

Python 3.8+, standard library only.

  codemap.py put picture.drawio -m "first draft"   # agent: add a version, show it
  codemap.py wait                                   # agent: block until the person saves
  codemap.py diff 1 2                               # what changed between two versions
  codemap.py log                                    # list versions
  codemap.py open                                   # open the editor in the browser
  codemap.py stop                                   # stop the local server
"""
import argparse, base64, html, json, os, re, secrets, subprocess, sys, time
import urllib.parse, urllib.request, webbrowser, zlib
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def default_dir():
    """Outside the project, so the agent's tools do not show every version as a changed file."""
    if os.environ.get("CODEMAP_DIR"):
        return os.environ["CODEMAP_DIR"]
    project = re.sub(r"[^A-Za-z0-9._]+", "-", os.getcwd()).strip("-")
    return os.path.join(os.path.expanduser("~"), ".codemap", project)

DEFAULT_PORT = 7717
DEFAULT_EDITOR = "https://embed.diagrams.net/"

def is_wsl():
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    try:
        with open("/proc/version") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False

def open_browser(url):
    """True when a browser was asked to show the address."""
    if is_wsl():
        url = url.replace("127.0.0.1", "localhost")
        system32 = "/mnt/c/Windows/System32/"
        for cmd in (["wslview", url],
                    ["cmd.exe", "/c", "start", "", url],
                    [system32 + "cmd.exe", "/c", "start", "", url],
                    ["powershell.exe", "-NoProfile", "-Command", "Start-Process", url],
                    [system32 + "WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-Command", "Start-Process", url]):
            try:
                cwd = "/mnt/c" if os.path.isdir("/mnt/c") else None
                if subprocess.run(cmd, cwd=cwd, timeout=5, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode == 0:
                    return True
            except (OSError, subprocess.SubprocessError):
                pass
        return False
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False

# ---------------------------------------------------------------- store

class Store:
    """Numbered, write-once versions in one folder."""

    def __init__(self, path):
        self.path = os.path.abspath(path)

    def ensure(self):
        os.makedirs(self.path, exist_ok=True)

    def file(self, n, ext="drawio"):
        return os.path.join(self.path, "v%03d.%s" % (n, ext))

    def log(self):
        p = os.path.join(self.path, "log.jsonl")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def latest(self):
        entries = self.log()
        return entries[-1] if entries else None

    def entry(self, n):
        for e in self.log():
            if e["version"] == n:
                return e
        raise SystemExit("There is no version %s in %s" % (n, self.path))

    def read(self, n):
        with open(self.file(n), encoding="utf-8") as f:
            return f.read()

    def add(self, xml, author, note="", png=None, base=None):
        """Write the next version. Files are created exclusively, so a version
        can never replace another, and are then made read-only."""
        self.ensure()
        n = (self.latest() or {"version": 0})["version"]
        while True:
            n += 1
            try:
                fd = os.open(self.file(n), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
                break
            except FileExistsError:
                continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(xml)
        if png:
            with open(self.file(n, "png"), "wb") as f:
                f.write(png)
            os.chmod(self.file(n, "png"), 0o444)
        entry = {"version": n, "author": author, "note": note, "base": base,
                 "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        with open(os.path.join(self.path, "log.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return entry

    # the last version the agent has looked at
    def seen(self):
        try:
            with open(os.path.join(self.path, "seen")) as f:
                return int(f.read().strip())
        except (OSError, ValueError):
            return 0

    def set_seen(self, n):
        with open(os.path.join(self.path, "seen"), "w") as f:
            f.write(str(n))

    def server_info(self):
        try:
            with open(os.path.join(self.path, "server.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

# ---------------------------------------------------------------- reading a picture

def _inflate(text):
    """draw.io can store a page compressed: base64, raw deflate, url-encoded."""
    raw = zlib.decompress(base64.b64decode(text), -15)
    return urllib.parse.unquote(raw.decode("utf-8"))

def _style(text):
    out = {}
    for part in (text or "").split(";"):
        if not part:
            continue
        k, _, v = part.partition("=")
        out[k] = v
    return out

def _plain(label):
    """A label as lines of plain text (labels may be HTML)."""
    t = re.sub(r"(?i)<br\s*/?>|</div>|</p>|</li>|</h\d>", "\n", label or "")
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    return [re.sub(r"\s+", " ", l).strip() for l in t.split("\n") if l.strip()]

def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default

def _fmt(v):
    return str(int(round(v)))

class Cell:
    def __init__(self, el, wrapper=None):
        a = el.attrib
        self.id = (wrapper.attrib if wrapper is not None else a).get("id")
        self.label = (wrapper.attrib.get("label", "") if wrapper is not None else a.get("value", ""))
        self.style_text = a.get("style", "")
        self.style = _style(self.style_text)
        self.is_edge = a.get("edge") == "1"
        self.is_vertex = a.get("vertex") == "1"
        self.parent = a.get("parent")
        self.source, self.target = a.get("source"), a.get("target")
        g = el.find("mxGeometry")
        self.x = self.y = self.w = self.h = 0.0
        self.relative = False
        self.points, self.ends = [], {}
        if g is not None:
            self.x, self.y = _num(g.get("x")), _num(g.get("y"))
            self.w, self.h = _num(g.get("width")), _num(g.get("height"))
            self.relative = g.get("relative") == "1"
            for p in g.findall("mxPoint"):
                self.ends[p.get("as")] = (_num(p.get("x")), _num(p.get("y")))
            arr = g.find("Array")
            if arr is not None:
                self.points = [(_num(p.get("x")), _num(p.get("y"))) for p in arr.findall("mxPoint")]

    def lines(self):
        return _plain(self.label)

    def title(self):
        ls = self.lines()
        if not ls:
            return ""
        t = ls[0]
        return t if len(t) <= 70 else t[:67] + "..."

    def kind(self):
        s = self.style
        if self.is_edge:
            return "arrow"
        if "swimlane" in s or s.get("container") == "1":
            return "area"
        shape = s.get("shape", "")
        if shape.startswith("stencil("):
            return "freehand drawing"
        if "text" in s or (s.get("strokeColor") == "none" and s.get("fillColor") == "none"):
            return "text"
        if "ellipse" in s:
            return "ellipse"
        if "rhombus" in s:
            return "diamond"
        if shape in ("note", "note2"):
            return "note"
        if shape:
            return shape + " shape"
        return "box"

class Page:
    def __init__(self, el):
        self.id, self.name = el.get("id"), el.get("name") or ""
        model = el.find("mxGraphModel")
        if model is None and (el.text or "").strip():
            model = ET.fromstring(_inflate(el.text.strip()))
        self.cells = {}
        root = model.find("root") if model is not None else None
        for child in (root if root is not None else []):
            if child.tag == "mxCell":
                c = Cell(child)
            else:  # <object> / <UserObject> wrapping an mxCell
                inner = child.find("mxCell")
                if inner is None:
                    continue
                c = Cell(inner, wrapper=child)
            if c.id is not None:
                self.cells[c.id] = c

    def drawn(self):
        return [c for c in self.cells.values() if c.is_edge or c.is_vertex]

    def abs_pos(self, c):
        x, y, p, hops = c.x, c.y, self.cells.get(c.parent), 0
        while p is not None and hops < 50:
            if p.is_vertex:
                x, y = x + p.x, y + p.y
            p, hops = self.cells.get(p.parent), hops + 1
        return x, y

    def container(self, c):
        p = self.cells.get(c.parent)
        return p if p is not None and (p.is_vertex or p.is_edge) else None

    def box_at(self, pt, skip=None):
        """The smallest box that contains a point (for loose arrow ends)."""
        best = None
        for c in self.cells.values():
            if not c.is_vertex or c is skip or c.relative:
                continue
            x, y = self.abs_pos(c)
            if skip is not None and c.w * c.h <= skip.w * skip.h:
                continue
            if x <= pt[0] <= x + c.w and y <= pt[1] <= y + c.h:
                if best is None or c.w * c.h < best.w * best.h:
                    best = c
        return best

    def name_of(self, c):
        if c is None:
            return "nothing"
        t = c.title()
        if c.is_edge:
            a, b = self.end_name(c, "source"), self.end_name(c, "target")
            return 'arrow %sfrom %s to %s' % ('"%s" ' % t if t else "", a, b)
        if t:
            return '%s "%s"' % (c.kind(), t)
        return "unlabeled %s #%s" % (c.kind(), c.id)

    def end_name(self, c, which):
        other = self.cells.get(c.source if which == "source" else c.target)
        if other is not None:
            return self.name_of(other) if not other.is_edge else "another arrow"
        pt = c.ends.get(which + "Point")
        if pt:
            near = self.box_at(pt)
            where = "(%s,%s)" % (_fmt(pt[0]), _fmt(pt[1]))
            return "a loose end at %s%s" % (where, ", over " + self.name_of(near) if near else "")
        return "a loose end"

    def edge_labels(self, c):
        """draw.io keeps extra arrow labels as child cells of the arrow."""
        out = [c.title()] if c.title() else []
        for k in self.cells.values():
            if k.parent == c.id and k.title():
                out.append(k.title())
        return out

def parse(xml):
    root = ET.fromstring(xml)
    if root.tag == "mxGraphModel":
        wrap = ET.Element("diagram", {"id": "page", "name": "Page-1"})
        wrap.append(root)
        return [Page(wrap)]
    return [Page(d) for d in root.findall("diagram")]

# ---------------------------------------------------------------- describing changes

ARROWHEADS = {
    ("block", "0"): "hollow triangle (UML inherits / implements)",
    ("block", "1"): "filled triangle",
    ("classic", "1"): "plain arrowhead", ("classic", "0"): "hollow plain arrowhead",
    ("open", "1"): "open arrowhead", ("open", "0"): "open arrowhead",
    ("diamond", "0"): "hollow diamond (UML aggregation)", ("diamondThin", "0"): "hollow diamond (UML aggregation)",
    ("diamond", "1"): "filled diamond (UML composition)", ("diamondThin", "1"): "filled diamond (UML composition)",
    ("none", "1"): "no arrowhead", ("none", "0"): "no arrowhead",
}

def arrow_look(c):
    s = c.style
    parts = ["dashed line" if s.get("dashed") == "1" else "solid line"]
    end = ARROWHEADS.get((s.get("endArrow", "classic"), s.get("endFill", "1")),
                         "%s arrowhead" % s.get("endArrow", "classic"))
    parts.append(end + " at the end")
    start = s.get("startArrow", "none")
    if start != "none":
        parts.append(ARROWHEADS.get((start, s.get("startFill", "1")), start + " arrowhead") + " at the start")
    if s.get("strokeColor") and s["strokeColor"] not in ("default", "#000000"):
        parts.append("color " + s["strokeColor"])
    return ", ".join(parts)

def describe_new(page, c):
    if c.is_edge:
        labels = page.edge_labels(c)
        txt = "arrow from %s to %s" % (page.end_name(c, "source"), page.end_name(c, "target"))
        if labels:
            txt += ', labeled "%s"' % '" / "'.join(labels)
        return txt + " (%s)" % arrow_look(c)
    x, y = page.abs_pos(c)
    txt = "%s at (%s,%s), size %sx%s" % (page.name_of(c), _fmt(x), _fmt(y), _fmt(c.w), _fmt(c.h))
    box = page.container(c)
    if box is not None:
        txt += ", inside " + page.name_of(box)
    else:
        under = page.box_at((x + c.w / 2, y + c.h / 2), skip=c)
        if under is not None:
            txt += ", drawn on top of " + page.name_of(under)
    if c.style.get("fillColor") not in (None, "default", "none", "#ffffff"):
        txt += ", fill " + c.style["fillColor"]
    rest = c.lines()[1:]
    if rest:
        more = " | ".join(rest[:6])
        txt += "\n      text: " + (more if len(more) < 300 else more[:297] + "...")
    return txt

def _is_arrow_label(page, c):
    p = page.cells.get(c.parent)
    return p is not None and p.is_edge

def diff_pages(old, new):
    """Return (added, removed, changed) as lists of plain sentences."""
    added, removed, changed = [], [], []
    o, n = old.cells, new.cells
    for cid, c in n.items():
        if not (c.is_edge or c.is_vertex) or cid in o:
            continue
        if _is_arrow_label(new, c):
            if c.parent in o:
                changed.append('%s got the label "%s"' % (new.name_of(n[c.parent]), c.title()))
            continue
        added.append(describe_new(new, c))
    for cid, c in o.items():
        if not (c.is_edge or c.is_vertex) or cid in n:
            continue
        if _is_arrow_label(old, c):
            if c.parent in n:
                changed.append('%s lost the label "%s"' % (old.name_of(o[c.parent]), c.title()))
            continue
        removed.append(old.name_of(c))
    moved_with_parent = set()
    for cid, c in n.items():
        if cid not in o or not (c.is_edge or c.is_vertex):
            continue
        b, notes = o[cid], []
        name = new.name_of(c)
        if b.lines() != c.lines():
            if b.title() != c.title():
                notes.append('label changed from "%s" to "%s"' % (b.title(), c.title()))
            else:
                gone = [l for l in b.lines() if l not in c.lines()]
                came = [l for l in c.lines() if l not in b.lines()]
                if gone:
                    notes.append("text removed: " + " | ".join(gone[:8]))
                if came:
                    notes.append("text added: " + " | ".join(came[:8]))
        if c.is_edge:
            if (b.source, b.target) != (c.source, c.target) or \
               (not c.source and b.ends.get("sourcePoint") != c.ends.get("sourcePoint")) or \
               (not c.target and b.ends.get("targetPoint") != c.ends.get("targetPoint")):
                notes.append("now goes from %s to %s (was from %s to %s)" % (
                    new.end_name(c, "source"), new.end_name(c, "target"),
                    old.end_name(b, "source"), old.end_name(b, "target")))
            elif b.points != c.points:
                notes.append("was rerouted")
            if arrow_look(b) != arrow_look(c):
                notes.append("look changed to: %s (was: %s)" % (arrow_look(c), arrow_look(b)))
        else:
            if b.parent != c.parent:
                notes.append("moved into %s (was in %s)" % (
                    new.name_of(new.container(c)) if new.container(c) else "the open canvas",
                    old.name_of(old.container(b)) if old.container(b) else "the open canvas"))
            (ox, oy), (nx, ny) = old.abs_pos(b), new.abs_pos(c)
            dx, dy = nx - ox, ny - oy
            if abs(dx) >= 1 or abs(dy) >= 1:
                if (b.x, b.y) == (c.x, c.y) and b.parent == c.parent:
                    moved_with_parent.add(cid)  # only its container moved
                else:
                    notes.append("moved %s" % _direction(dx, dy))
            if abs(b.w - c.w) >= 1 or abs(b.h - c.h) >= 1:
                notes.append("resized from %sx%s to %sx%s" % (_fmt(b.w), _fmt(b.h), _fmt(c.w), _fmt(c.h)))
            keys = ("fillColor", "strokeColor", "fontColor", "dashed", "shape", "strokeWidth", "opacity")
            diffs = ["%s %s -> %s" % (k, b.style.get(k, "default"), c.style.get(k, "default"))
                     for k in keys if b.style.get(k) != c.style.get(k)]
            if diffs:
                notes.append("look changed: " + ", ".join(diffs))
        if notes:
            changed.append(name + ": " + "; ".join(notes))
    return added, removed, changed

def _direction(dx, dy):
    parts = []
    if abs(dx) >= 1:
        parts.append("%s %s" % (_fmt(abs(dx)), "right" if dx > 0 else "left"))
    if abs(dy) >= 1:
        parts.append("%s %s" % (_fmt(abs(dy)), "down" if dy > 0 else "up"))
    return " and ".join(parts)

def report(old_xml, new_xml):
    old_pages, new_pages = parse(old_xml), parse(new_xml)
    old_by = {p.id: p for p in old_pages}
    out = []
    many = len(new_pages) > 1 or len(old_pages) > 1
    for i, p in enumerate(new_pages):
        # one-page files: match by position, because ids can differ between writers
        q = old_by.get(p.id) or (old_pages[i] if not many and old_pages else None)
        head = 'Page "%s"' % p.name if many else None
        if q is None:
            out.append('%s is new, with %d things on it:' % (head or "The page", len(p.drawn())))
            out += ["  + " + describe_new(p, c) for c in p.drawn() if not _is_arrow_label(p, c)]
            continue
        added, removed, changed = diff_pages(q, p)
        if head and (added or removed or changed):
            out.append(head)
        if added:
            out.append("Added (%d)" % len(added))
            out += ["  + " + a for a in added]
        if removed:
            out.append("Removed (%d)" % len(removed))
            out += ["  - " + r for r in removed]
        if changed:
            out.append("Changed (%d)" % len(changed))
            out += ["  ~ " + c for c in changed]
    new_ids = {p.id for p in new_pages}
    if many:
        out += ['Page "%s" was removed' % p.name for p in old_pages if p.id not in new_ids]
    return "\n".join(out) if out else "Nothing changed in the picture."

# ---------------------------------------------------------------- local server

PAGE = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>codemap</title>
<style>
 html,body{margin:0;height:100%;font:14px system-ui,sans-serif;background:#f6f8fa}
 #bar{height:40px;display:flex;align-items:center;gap:12px;padding:0 12px;background:#24292f;color:#fff}
 #bar b{font-size:15px} #status{opacity:.85} #spacer{flex:1}
 select,button{font:inherit;padding:3px 8px} button:disabled{opacity:.4}
 #notice{display:none;background:#fff8c5;color:#24292f;padding:6px 12px;border-bottom:1px solid #d4a72c}
 iframe{border:0;width:100%;height:calc(100% - 40px);display:block}
 body.note iframe{height:calc(100% - 40px - 33px)}
</style></head><body>
<div id="bar"><b>codemap</b><span id="ver"></span><span id="status">Starting the editor...</span>
 <span id="spacer"></span><button id="back" title="Older version">&#9664; Back</button>
 <label>Version <select id="pick"></select></label>
 <button id="fwd" title="Newer version">Forward &#9654;</button></div>
<div id="notice"><span id="ntext"></span> <button id="nload">Load it</button> <button id="nkeep">Keep mine</button></div>
<iframe id="ed"></iframe>
<script>
const CFG = __CFG__;
const ed = document.getElementById('ed'), statusEl = document.getElementById('status');
const verEl = document.getElementById('ver'), pick = document.getElementById('pick');
const notice = document.getElementById('notice');
let loaded = 0, dirty = false, ready = false, pending = null, timer = null, offered = 0, log = [];
const editorOrigin = new URL(CFG.editor, location.href).origin;
const q = 'embed=1&proto=json&spin=1&libraries=1&format=0&saveAndExit=0&noExitBtn=1&modified=unsavedChanges';
ed.src = CFG.editor + (CFG.editor.includes('?') ? '&' : '?') + q;
const send = m => ed.contentWindow.postMessage(JSON.stringify(m), editorOrigin);
const who = a => a === 'human' ? 'you' : 'Claude';
const name = n => 'v' + String(n).padStart(3, '0');

async function api(path, body) {
  const r = await fetch(path, body ? {method: 'POST', headers: {'Content-Type': 'application/json',
    'X-Codemap-Token': CFG.token}, body: JSON.stringify(body)} : {});
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
function showLog() {
  pick.innerHTML = '';
  for (const e of log.slice().reverse()) {
    const o = document.createElement('option');
    o.value = e.version; o.textContent = name(e.version) + ' by ' + who(e.author) + (e.note ? ': ' + e.note : '');
    pick.appendChild(o);
  }
  pick.value = loaded;
  const vs = log.map(e => e.version), i = vs.indexOf(loaded);
  document.getElementById('back').disabled = i <= 0;
  document.getElementById('fwd').disabled = i < 0 || i >= vs.length - 1;
}
function go(n) {
  if (n === loaded) return;
  if (dirty && !confirm('You have unsaved changes. Open ' + name(n) + ' anyway?')) { pick.value = loaded; return; }
  load(n);
}
function step(d) {
  const vs = log.map(e => e.version), i = vs.indexOf(loaded) + d;
  if (i >= 0 && i < vs.length) go(vs[i]);
}
document.getElementById('back').onclick = () => step(-1);
document.getElementById('fwd').onclick = () => step(1);
async function load(n) {
  const v = await api('/api/version/' + n);
  send({action: 'load', xml: v.xml, autosave: 1, title: name(n) + '.drawio'});
  loaded = n; dirty = false; offered = Math.max(offered, n);
  verEl.textContent = name(n) + ' by ' + who(v.author);
  statusEl.textContent = v.note ? '"' + v.note + '"' : '';
  hideNotice(); showLog();
}
function hideNotice() { notice.style.display = 'none'; document.body.classList.remove('note'); }
async function finishSave(png) {
  clearTimeout(timer);
  const xml = pending; pending = null;
  if (xml === null) return;
  try {
    const e = await api('/api/save', {xml, png, base: loaded});
    loaded = e.version; offered = e.version; dirty = false;
    verEl.textContent = name(e.version) + ' by you';
    statusEl.textContent = 'Saved. Claude can see it now.';
    send({action: 'status', message: 'Saved as ' + name(e.version), modified: false});
    await refresh();
  } catch (err) { statusEl.textContent = 'Could not save: ' + err.message; }
}
window.addEventListener('message', ev => {
  if (ev.source !== ed.contentWindow || typeof ev.data !== 'string' || !ev.data) return;
  let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
  if (m.event === 'init') { ready = true; refresh(true); }
  else if (m.event === 'autosave') { dirty = true; statusEl.textContent = 'Not saved yet. Press Ctrl+S or Save.'; }
  else if (m.event === 'save') {
    pending = m.xml; statusEl.textContent = 'Saving...';
    send({action: 'export', format: 'png', scale: 1.5, background: '#ffffff', spin: 'Saving'});
    timer = setTimeout(() => finishSave(null), 15000);   // save without a preview if the export never comes
  }
  else if (m.event === 'export' && pending !== null) finishSave(m.data);
});
async function refresh(first) {
  if (!ready) return;
  const s = await api('/api/state'); log = s.log;
  const latest = log.length ? log[log.length - 1] : null;
  if (!latest) { statusEl.textContent = 'Waiting for the first picture...'; return; }
  if (first || loaded === 0) return load(latest.version);
  if (latest.version > loaded && latest.version > offered && pending === null) {
    if (!dirty) return load(latest.version);
    offered = latest.version;
    document.getElementById('ntext').textContent = who(latest.author) === 'Claude'
      ? 'Claude made ' + name(latest.version) + ' while you have unsaved changes.'
      : name(latest.version) + ' was saved elsewhere while you have unsaved changes.';
    document.getElementById('nload').onclick = () => load(latest.version);
    notice.style.display = 'block'; document.body.classList.add('note');
  }
  showLog();
}
document.getElementById('nkeep').onclick = hideNotice;
pick.onchange = () => go(Number(pick.value));
setInterval(() => refresh().catch(() => {}), 1500);
</script></body></html>
"""

MIME = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
        ".png": "image/png", ".gif": "image/gif", ".json": "application/json", ".xml": "text/xml",
        ".txt": "text/plain", ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2",
        ".ttf": "font/ttf", ".jpg": "image/jpeg", ".properties": "text/plain"}

def make_handler(store, editor_url, editor_dir, token):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body)
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("json") else ""))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store" if not self.path.startswith("/drawio/") else "max-age=3600")
            self.end_headers()
            self.wfile.write(body)

        def _local(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self._local():
                return self._send(403, {"error": "local use only"})
            path = urllib.parse.urlparse(self.path).path
            if path == "/":
                cfg = {"editor": "/drawio/index.html" if editor_dir else editor_url, "token": token}
                return self._send(200, PAGE.replace("__CFG__", json.dumps(cfg)), "text/html")
            if path == "/api/state":
                return self._send(200, {"log": store.log(), "dir": store.path})
            m = re.fullmatch(r"/api/version/(\d+)", path)
            if m:
                n = int(m.group(1))
                try:
                    e = store.entry(n)
                except SystemExit:
                    return self._send(404, {"error": "no such version"})
                return self._send(200, dict(e, xml=store.read(n)))
            if editor_dir and path.startswith("/drawio/"):
                rel = urllib.parse.unquote(path[len("/drawio/"):]) or "index.html"
                full = os.path.realpath(os.path.join(editor_dir, rel))
                if not full.startswith(os.path.realpath(editor_dir) + os.sep) or not os.path.isfile(full):
                    return self._send(404, "not found", "text/plain")
                with open(full, "rb") as f:
                    return self._send(200, f.read(), MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream"))
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._local() or self.headers.get("X-Codemap-Token") != token:
                return self._send(403, {"error": "not allowed"})
            if urllib.parse.urlparse(self.path).path != "/api/save":
                return self._send(404, {"error": "not found"})
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            xml = data.get("xml") or ""
            try:
                parse(xml)
            except Exception as e:
                return self._send(400, {"error": "that is not a draw.io picture: %s" % e})
            png = None
            uri = data.get("png") or ""
            if uri.startswith("data:image/png;base64,"):
                png = base64.b64decode(uri.split(",", 1)[1])
            entry = store.add(xml, "human", png=png, base=data.get("base"))
            self._send(200, entry)
    return Handler

def cmd_serve(args, store):
    store.ensure()
    token = secrets.token_urlsafe(16)
    editor_dir = os.path.abspath(args.editor_dir) if args.editor_dir else None
    handler = make_handler(store, args.editor, editor_dir, token)
    port = args.port
    for _ in range(20):
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            port += 1
    else:
        raise SystemExit("No free port near %d" % args.port)
    info = {"port": port, "pid": os.getpid(), "url": "http://127.0.0.1:%d/" % port}
    with open(os.path.join(store.path, "server.json"), "w") as f:
        json.dump(info, f)
    print("codemap editor at %s (versions in %s)" % (info["url"], store.path), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            os.remove(os.path.join(store.path, "server.json"))
        except OSError:
            pass

def server_alive(store):
    info = store.server_info()
    if not info:
        return None
    try:
        with urllib.request.urlopen(info["url"] + "api/state", timeout=2) as r:
            if os.path.samefile(json.load(r)["dir"], store.path):
                return info
    except Exception:
        pass
    return None

def ensure_server(args, store):
    """Start the server in the background if it is not running. Returns (info, started)."""
    info = server_alive(store)
    if info:
        return info, False
    store.ensure()
    cmd = [sys.executable, os.path.abspath(__file__), "--dir", store.path, "serve",
           "--port", str(args.port), "--editor", args.editor]
    if args.editor_dir:
        cmd += ["--editor-dir", args.editor_dir]
    out = open(os.path.join(store.path, "server.log"), "a")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, **kw)
    for _ in range(50):
        time.sleep(0.1)
        info = server_alive(store)
        if info:
            return info, True
    raise SystemExit("The local server did not start. See %s" % os.path.join(store.path, "server.log"))

def show(info, started, args):
    if started and not args.no_open:
        if open_browser(info["url"]):
            print("Editor: %s (opened in the browser)" % info["url"])
        else:
            print("Editor: %s (could not open a browser: ask the person to open this address)" % info["url"])
    elif started:
        print("Editor: %s" % info["url"])
    else:
        print("Editor: %s (an open tab picks up the new version by itself)" % info["url"])

# ---------------------------------------------------------------- commands

def cmd_put(args, store):
    with open(args.file, encoding="utf-8") as f:
        xml = f.read()
    try:
        pages = parse(xml)
    except Exception as e:
        raise SystemExit("%s is not a draw.io picture: %s" % (args.file, e))
    if not pages:
        raise SystemExit("%s has no pages" % args.file)
    entry = store.add(xml, "claude", note=args.message or "")
    store.set_seen(entry["version"])
    print("Saved as v%03d: %s" % (entry["version"], store.file(entry["version"])))
    if args.script:
        import shutil
        kept = store.file(entry["version"], "py")
        shutil.copyfile(args.script, kept)
        os.chmod(kept, 0o444)
        print("Script kept as: %s" % kept)
    info, started = ensure_server(args, store)
    show(info, started, args)

def cmd_open(args, store):
    info, started = ensure_server(args, store)
    show(info, True if not args.no_open else started, args)

def print_version_report(store, entry):
    n = entry["version"]
    base = entry.get("base") or n - 1
    print("v%03d was saved by %s%s" % (n, "the person" if entry["author"] == "human" else "Claude",
                                        ", on top of v%03d" % base if base else ""))
    print("File:    %s" % store.file(n))
    if os.path.exists(store.file(n, "png")):
        print("Picture: %s" % store.file(n, "png"))
    if base and os.path.exists(store.file(base)):
        print()
        print(report(store.read(base), store.read(n)))

def cmd_wait(args, store):
    ensure_server(args, store)
    deadline = time.time() + args.timeout
    while True:
        seen = store.seen()
        fresh = [e for e in store.log() if e["version"] > seen and e["author"] == "human"]
        if fresh:
            for i, e in enumerate(fresh):
                if i:
                    print("\n" + "-" * 60 + "\n")
                print_version_report(store, e)
            store.set_seen(fresh[-1]["version"])
            return 0
        if time.time() >= deadline:
            print("No save yet after %d seconds. Run wait again to keep waiting." % args.timeout)
            return 3
        time.sleep(0.5)

def cmd_diff(args, store):
    print(report(store.read(args.old), store.read(args.new)))

def cmd_log(args, store):
    entries = store.log()
    if not entries:
        print("No versions yet in %s" % store.path)
    for e in entries:
        print("v%03d  %s  %-6s  %s" % (e["version"], e["time"], "person" if e["author"] == "human" else "Claude", e.get("note") or ""))

def cmd_stop(args, store):
    info = server_alive(store)
    if not info:
        print("The server is not running.")
        return
    import signal
    os.kill(info["pid"], signal.SIGTERM)
    try:
        os.remove(os.path.join(store.path, "server.json"))
    except OSError:
        pass
    print("Stopped.")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=default_dir(),
                    help="folder that holds the versions (default: $CODEMAP_DIR, else ~/.codemap/<project path>)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def server_opts(p):
        p.add_argument("--port", type=int, default=DEFAULT_PORT)
        p.add_argument("--editor", default=os.environ.get("CODEMAP_EDITOR", DEFAULT_EDITOR),
                       help="address of a draw.io editor (default: %s)" % DEFAULT_EDITOR)
        p.add_argument("--editor-dir", default=os.environ.get("CODEMAP_EDITOR_DIR"),
                       help="folder with a copy of the draw.io web app, to work fully offline")
        p.add_argument("--no-open", action="store_true", help="do not open the browser")

    p = sub.add_parser("put", help="add a picture as the next version and show it"); server_opts(p)
    p.add_argument("file"); p.add_argument("-m", "--message", help="a short note about this version")
    p.add_argument("--script", help="the script that drew this picture; a copy is kept next to the version")
    p.set_defaults(fn=cmd_put)
    p = sub.add_parser("wait", help="block until the person saves, then say what changed"); server_opts(p)
    p.add_argument("--timeout", type=int, default=540, help="seconds to wait (default 540)")
    p.set_defaults(fn=cmd_wait)
    p = sub.add_parser("diff", help="what changed between two versions")
    p.add_argument("old", type=int); p.add_argument("new", type=int); p.set_defaults(fn=cmd_diff)
    p = sub.add_parser("log", help="list versions"); p.set_defaults(fn=cmd_log)
    p = sub.add_parser("open", help="open the editor in the browser"); server_opts(p); p.set_defaults(fn=cmd_open)
    p = sub.add_parser("serve", help="run the local server in the foreground"); server_opts(p); p.set_defaults(fn=cmd_serve)
    p = sub.add_parser("stop", help="stop the local server"); p.set_defaults(fn=cmd_stop)
    args = ap.parse_args()
    sys.exit(args.fn(args, Store(args.dir)) or 0)

if __name__ == "__main__":
    main()
