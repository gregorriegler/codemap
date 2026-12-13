---
name: codemap
description: Discuss code design with the user through an editable picture. Use when the user wants to see, sketch, or agree on the structure of code (objects, roles, dependencies, flows, a design problem, a target design), or says "draw it", "show me", "map this", or "codemap". Also use it without being asked when your own answer about design or architecture would relate two or more classes, functions or files by name.
---

# codemap: talk about code through a picture

The picture is called a **code map**: drawn for one question, showing real
code as evidence, with whatever boxes and arrows that question needs.

Text about design leans on names: this class calls that function in that
file. The user often does not have those names in their head, and then the
paragraph does not help them. The picture gives them the context: every name
is shown where it lives, with its code and its relations. So when you are
about to explain design in a text that relates two or more named things,
draw it instead, also when the user did not ask for a picture. Two sentences
about one thing stay text.

You draw a draw.io picture of the code. The user edits it in the draw.io editor
in their browser and saves. You read what they changed and answer with a new
picture. Repeat until you both agree. Every save, yours or theirs, becomes a
new numbered version that is never overwritten.

The tool is `scripts/codemap.py`, next to this file. It needs Python 3.8+ and
nothing else. Run it from the root of the user's project. Versions land in
`~/.codemap/<project path>/`, outside the project, so they don't show up as
changed files; `put` prints where. Below, `codemap` means `python3 <this skill's folder>/scripts/codemap.py`.

## The loop

1. Read the code that the user's question is about.
2. Draw the picture with the helpers (see "Drawing"). Save the `.drawio` file
   to a scratch path, not into the versions folder.
3. `codemap put <file> -m "<one line on what this version shows>" --script <your script>`
   This stores the next version, keeps a copy of the script beside it
   (`v003.py`), and opens the editor in the user's browser. A tab
   that is already open switches to the new version by itself. If it says
   it could not open a browser, give the user the address it printed.
4. Tell the user in one or two lines what the picture shows. Then start
   `codemap wait --timeout 3500` as a background task and end your turn. Do
   not block on it in the foreground: the user may answer in the chat
   instead, and must be able to. Keep one wait running at a time. When the
   task ends with exit code 3 there was no save yet: start it again.
5. When `wait` returns, read its change list, then look at the PNG it names.
   Freehand strokes, strike-throughs and hand-drawn arrows only make sense in
   the PNG. Say back in plain words what you understood from their changes.
6. The user's version is a message to you, not the next draft. They move a
   box, rename a class or method, delete something, or draw on the picture by
   hand to show what they want. Do not edit their file. Take the script of
   your last version, change it to carry what they meant, and draw a clean
   new picture: a rename becomes the new name, a deletion is left out, a
   hand-drawn arrow becomes a real arrow, a box moved into another area is
   made inside that area. Leave their scribbles out of your redraw. If a
   change can be read in more than one way, say how you read it.
7. `put` the redraw. Repeat from step 4 until the user says you agree.
8. When you agree, the last version is the reference. Use it as the target
   for a refactoring, or put its PNG into a specification.

Other commands: `codemap log`, `codemap diff <old> <new>`, `codemap open`,
`codemap stop`. Never edit or delete files in the versions folder.

## What to draw

The goal is that the user sees the design for themselves. Show what exists.
Do not label things as good or bad.

- Draw the shape of the question, not the whole system. Leave out everything
  that does not bear on it.
- Show whole objects with their role in one line. Do not show a lone method
  without the object it belongs to.
- An overarching area (a layer, a package, a bounded context) appears once, as
  one container that holds its objects.
- Things that live in the same file sit together inside one `p.file(...)`
  container, so the picture shows that they share a file. A file with only
  one box on the picture needs no container; the box header names the file.
- Every box sits inside the area it belongs to. A box for a file in
  `application/` goes inside the Application area. No box floats outside.
- Whatever the map highlights or points at is also shown where it is defined.
  No arrow or highlight may refer to something the map does not show. If the
  code has no named definition (a plain callable, for example), give it its
  own box and say so.
- Three colors have a meaning, and nothing else may use them. Orange says
  "look here, this is what we are talking about". Green is added, red is
  removed. Before proposing any change, draw what exists and point at the
  problem in orange: `mark=` for code lines, `p.mark(box, "look")` for a
  box, `status="look"` for an arrow, and one orange `p.note(...,
  color="#bc4c00")` that says it in a sentence. Orange points, it does not
  judge.
- Purple belongs to the person. What they add in the editor is purple unless
  they pick one of the three colors, so purple says who drew it and nothing
  about what it means: read the mark itself. Never draw in purple yourself.
- Prefer real code over summaries. When several places do a similar thing, put
  their code side by side and align matching lines row by row, leaving visible
  gaps where one place lacks a line the others have.
- Name files and line numbers in box headers so the user can find the code.
- Arrows carry meaning: label them, and use UML styles when they fit.
- Keep arrows short. No arrow may loop around the outside of the picture.
  Give parallel arrows their own lanes so they never overlap.
- Order the boxes so that related boxes sit next to each other and arrows do
  not cross. Reorder before accepting a crossing.

## Drawing

Write a short throwaway Python script that uses `scripts/draw.py`. It reads
the real code from the files, colors it, places everything, routes the arrows
and does all the escaping. Keep the script out of the user's repo unless they
ask for it.

    import sys
    sys.path.insert(0, "<this skill's folder>/scripts")
    from draw import Picture

    p = Picture("How an event reaches the disk", "one line of context", root=".")
    app = p.area("Application", note="simple_agent/application")
    inf = p.area("Infrastructure", note="simple_agent/infrastructure")
    bus = p.code("SimpleEventBus", "delivers an event to its handlers",
                 file="simple_agent/application/event_bus.py", lines=(19, 34),
                 inside=app, focus=r"_handlers", mark=(32,))
    proto = p.box("EventStore", "what the application expects from a store",
                  inside=app, stereotype="protocol")
    store = p.code("FileEventStore", "appends events to a file",
                   file="simple_agent/infrastructure/file_event_store.py", lines=(27, 35), inside=inf)
    p.arrow(bus, store, "calls persist(event)", kind="uses")
    p.arrow(store, proto, "implements", kind="implements")
    p.save("/tmp/event-flow.drawio")

The helpers:

- `p.code(title, role, file=, lines=(first, last), inside=)` is a box with real
  code and line numbers. `text=` takes code you supply instead of a file.
  `focus=` is a regular expression for the names the picture is about (one
  name at a time, shown in orange). `mark=` is a tuple of line numbers to
  point at, with an orange background. For a refactoring step, `removed=`
  and `added=` are tuples of line numbers shown red and struck through, or
  green; with `text=` the lines count from 1.
- `p.box(title, role, inside=, stereotype=)` is an object without code.
- `p.cls(name, fields, methods, inside=, stereotype=, abstract=)` is a UML
  class box with divider lines. Members are UML text such as
  `"- _handlers: dict"` or `"+ publish(event)"`. Use it when the user asks
  for a class diagram; in a code map prefer boxes with real code.
- `p.aligned(title, role, keys, file=, pattern=, lines=, inside=)` is a code box
  with one row per key, so the same key sits on the same row in every aligned
  box, and a key that has no line leaves a hatched gap. `pattern` is a regular
  expression with one group that captures the key. Get the keys from the place
  that defines them: `keys = list(p.find(file, pattern))`. Use this whenever
  several places repeat a similar list; gaps and drift then show by themselves.
- `p.note(text, inside=)` is a free piece of text. Long lines wrap by
  themselves. With `about=box` the note sits right under that box and
  takes no room of its own in the row. Use `about=` whenever a note is about
  one box; without it the note is placed like a box, in the order it was made.
- `p.folder(name, inside=, direction=)` is a folder or package drawn as an
  area. Put folders inside folders and each box inside the folder it lives
  in. Use `direction="column"` for a folder's files; arrows then run through
  the space between neighboring folders. Choose this over a tree when the
  relations between the files matter; choose the tree when only the layout
  matters.
- `p.tree(title, role, path=, show=[...], focus=, added=[...], removed=[...])` is a
  file tree. Pick a few folders and files that convey the layout; do not list
  everything. Each folder gets a gray "… N more" line for what was left out.
  `added=` and `removed=` show a proposed layout: paths that would be added (green)
  or go away (red, struck through). Use it whenever the question touches where
  code lives, because folders and packages are something to agree on too.
- `p.file(name, inside=, direction=)` is a source file drawn as an area. Put
  the boxes of two or more things from the same file inside it.
- `p.area(name, note=, direction="row"|"column")` is a container. Make each
  area once.
- `p.arrow(source, target, label, kind=)` with kind `uses`, `depends`,
  `inherits`, `implements`, `has` (aggregation), `owns` (composition) or
  `line`. Arrows that would cross other boxes get a lane of their own below
  the row.
- An arrow end can be one row of a box: `code_box.line(34)` for a line
  number, `tree.line("application/events.py")` for a file in a tree,
  `aligned_box.line(key)` for a key. Use it to tie a file to the box that
  shows its content, or a call to the exact line that makes it. Such an arrow
  touches the end of that row's text and leaves its box to the right, so place
  what it points to on the right of that box or in the same column. Keep
  these arrows few.
- `p.save(path)` lays everything out and writes the file.

Things are placed left to right in the order you make them. `p.new_row()`
starts a new row below; `p.new_row(inside=area)` does the same for the boxes
of one area. Shape the picture for a 16:9 screen: stack areas and rows until
it is about that shape, instead of one long row. `save` warns when the
picture is much wider than a screen. Arrows between two rows run through the
gap between them, so put a box that many others point at in a middle row.
Order the boxes so that connected ones are neighbors.

For an order of events, use `Sequence` from the same file:

    from draw import Sequence
    s = Sequence("A user prompt gets saved", root=".")
    agent = s.actor("Agent", "application")
    bus = s.actor("SimpleEventBus", "application")
    s.call(agent, bus, "publish(event)")          # numbered step
    s.code("SimpleEventBus.publish()", "delivers an event",
           file="simple_agent/application/event_bus.py", lines=(31, 34))   # code behind that step
    s.call(bus, bus, "look up handlers")          # a call to itself
    s.reply(bus, agent)                           # dashed answer, not numbered
    s.save("/tmp/saved.drawio")

`s.code(...)` and `s.note(text)` attach to the step made just before them and
appear in a column on the right, marked with that step's number.

For a refactoring, draw the steps as a flip book with `Book`: one page per
small step, from "Today" to "Target". The user flips through the tabs at the
bottom of the editor.

    from draw import Book
    book = Book(root=".")
    for title, sub in pages:
        p = book.page(title, sub)          # a Picture; use all the helpers above
        ...
        p.mark(box, "added")               # a whole box: "added" or "removed" in this step
        p.arrow(a, b, "names 12", "depends", status="removed")
    book.save("/tmp/plan.drawio")

Rules for a flip book: every step is small and leaves the system working.
Make the same boxes in the same order on every page and give them a fixed
`width=`, so that nothing jumps when flipping. A thing that goes away is red
on the page of its step and absent afterwards. Every page must show its
whole change by itself, like a code diff: the user must never have to
remember the previous page. Inside a box, keep the old line in red and struck
through, and put the new line in green right below it:
`p.cls("Bus", [], [removed("+ subscribe(type, fn)"), added("+ subscribe(type, handler)")])`,
with `from draw import Book, removed, added`. The same works for the role of
a box, `p.box("Logger", [removed("subscribes 12 classes"), added("subscribes once")])`,
and for code with `removed=` and `added=` line numbers. Color a whole box
only when the whole box is added or removed. Put open decisions and
behavior changes of a step in a `p.note(...)` on that page.
`examples/refactoring_steps.py` shows the pattern.

Every picture you put comes from a script. Keep the script small and plain,
because the next round starts by changing it.

## The editor

By default the page loads the draw.io editor from embed.diagrams.net; the
picture stays on the user's machine. For offline use, pass
`--editor-dir <folder>` (or set `CODEMAP_EDITOR_DIR`) pointing at
`src/main/webapp` of a copy of https://github.com/jgraph/drawio.
