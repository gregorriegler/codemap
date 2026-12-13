<h1><img src="docs/logo.svg" width="56" align="absmiddle" alt="codemap logo">&nbsp;codemap</h1>

**Align with your coding agent on design, through drawing.**

![The editor: the picture on the left, the tools on the right](docs/editor.png)

Design is hard to talk about in text. A chat about architecture turns into
long explanations that neither side can check. A picture can be checked at a
glance.

codemap makes the picture the conversation. The agent reads the code and
draws what it learned: classes, real code, folders, arrows, a sequence, the
steps of a refactoring. The picture opens in an editor. You answer by
drawing: move a box, rename a class, cross something out, sketch an arrow.
When you save, the agent sees your marks and draws its answer. You go back
and forth until the picture shows what you both mean.

Then you build from it. The agreed picture becomes the target of a
refactoring, or part of a specification.

Every picture is kept as a numbered version that is never overwritten, so
you can always step back.

## One round, in pictures

**1. The agent draws.** Asked "who stores an event?", it reads the code and
draws this: three class boxes for the structure, two boxes with the real code.

![The agent's first picture](docs/story-1-agent-draws.png)

**2. You mark it up.** In the editor you take the red pen, circle the two
lines that catch the error, draw an arrow away from them and write
"who gets told?". Then you press Save.

![Your version, with a red loop, an arrow and a question](docs/story-2-you-mark.png)

The agent receives this picture, and this list:

    v002 was saved by the person, on top of v001

    Added (4)
      + unlabeled freehand drawing at (712,718), size 452x67, drawn on top of box "FileEventStore.persist()"
      + unlabeled freehand drawing at (492,716), size 217x45
      + unlabeled freehand drawing at (492,701), size 17x26
      + text "who gets told?" at (340,690), size 60x30

**3. The agent answers with a new picture.** It does not keep your scribbles.
It reads what you meant, changes its script, and redraws: the two lines are
marked in orange, the log file appears as the only place that hears about the
error, and a note says what that means for the caller.

![The agent's answer](docs/story-3-agent-answers.png)

You go on like this until the picture shows what you both mean.

## What a code map is

The picture is called a code map. It is drawn for the question at hand and
shows what exists, with little else, so that you can see the design for
yourself. The agent shows; you judge.

A code map is not a class diagram or a component diagram. It is drawn for one
question and may mix whatever that question needs: objects with their role,
real code with line numbers, UML arrows, lists side by side, a sequence, or
the steps of a refactoring.

## Install

Needs Python 3.8 or newer and a browser. Pygments is used for code colors if
it is installed; without it a simpler built-in colorer is used.

In Claude Code, one line installs it as a plugin and keeps it up to date:

    /plugin install codemap --marketplace gregorriegler/codemap

On versions before 2.1.275 it takes two lines in your shell:

    claude plugin marketplace add gregorriegler/codemap
    claude plugin install codemap@codemap

Then, in any project, ask Claude Code to "draw" or "map" some part of the
code, or type `/codemap:codemap`.

To work on codemap itself, link your clone as a plain skill instead. The
command is then `/codemap`:

    git clone https://github.com/gregorriegler/codemap
    mkdir -p ~/.claude/skills
    ln -s "$PWD/codemap/skills/codemap" ~/.claude/skills/codemap

## How the loop works

1. The agent reads the code and writes a short script that draws the picture.
2. `codemap.py put` stores it as the next version in `~/.codemap/<project path>/`
   and opens the editor. A tab that is already open switches to the new version.
3. `codemap.py wait` runs in the background until you press Save.
4. On your save, the agent gets a list of what changed in plain words
   (added, removed, moved, renamed, reconnected) and a PNG of your version,
   so it also sees what you drew by hand.
5. The agent treats your version as a message. It changes its script and
   draws a clean new picture. Repeat.

The versions live outside your project, in `~/.codemap/<project path>/`
(or `$CODEMAP_DIR`, or `--dir`):

    v001.drawio  v001.py        the agent's picture and the script that drew it
    v002.drawio  v002.png       your edit and a picture of it
    v003.drawio  v003.py        the agent's answer
    log.jsonl                   who saved what, and when

## What it can draw

**A class diagram.** UML class boxes and arrows: inherits, implements,
depends, uses, has, owns.

![A class diagram](docs/class-diagram.png)

**A code map that mixes class boxes with real code.** Structure where
structure matters, the actual lines where behavior matters. The first picture
of the story above is one.

**A sequence.** Numbered steps between participants, with the code behind a
step next to it.

![A sequence](docs/sequence.png)

**A refactoring as a flip book.** One page per small step, from "Today" to
"Target". The first page changes nothing. It shows what exists and points at
the problem in orange, which means "look here".

![Today, with the problem pointed out in orange](docs/refactoring-look.png)

Every step then shows its whole change on one page, like a code diff: red
lines are removed, green lines are added. You never have to remember the page
before.

![One step of a refactoring, shown as a diff](docs/refactoring-step.png)

This example came out of a real round: the map showed that nothing in the
code says which functions are event handlers, and the flip book is the way
there in five small steps.

**Folders as boxes in boxes.** Each file sits in the folder it lives in, and
the arrows show how the files relate across folders.

![Folders as nested areas](docs/folders.png)

**A file tree.** A few folders and files, enough to show the layout, with a
count of what was left out. A proposed layout shows what is added in green and what is
removed in red.

![A file tree, today and proposed](docs/file-tree.png)

**Aligned lists.** Similar places side by side, the same item on the same row,
a hatched gap where one place lacks it. Every row is the real line with its
line number.

![Aligned lists](docs/aligned-lists.png)

## Commands

The tool is `skills/codemap/scripts/codemap.py`.

    codemap.py put picture.drawio -m "note" --script draw_it.py
    codemap.py wait              wait until the person saves, then report
    codemap.py diff 1 3          what changed between two versions
    codemap.py log               list all versions
    codemap.py open              open the editor again
    codemap.py serve             run the local server in the foreground
    codemap.py stop              stop the local server

`--dir` before the command picks another folder for the versions.

## Drawing helpers

`skills/codemap/scripts/draw.py` turns a short script into a draw.io file.

| Helper | What it makes |
| --- | --- |
| `p.cls(...)` | a UML class box |
| `p.code(...)` | a box with real code from a file, with line numbers |
| `p.box(...)` | an object with its name and role |
| `p.folder(...)` | a folder or package as an area; folders nest |
| `p.file(...)` | a source file as an area; what lives in the file goes inside |
| `p.tree(...)` | a file tree with only the entries you pick |
| `p.area(...)` | a named container such as a layer or package |
| `p.new_row()` | start a new row, so a wide picture stays in shape |
| `p.arrow(...)` | uses, depends, inherits, implements, has, owns |
| `p.note(...)` | free text; `about=box` puts it under that box |
| `Sequence` | a sequence diagram with code attached to steps |
| `Book` | several pages in one file, for the steps of a refactoring |
| `removed(...)`, `added(...)` | a line that a step takes away or adds, red or green |
| `p.mark(box, "look")` | orange: this is what we are talking about |
| `p.aligned(...)` | a code box with one row per key, for side-by-side lists |

`examples/` has seven scripts that draw pictures of
https://github.com/gregorriegler/simple-agent, expected in a folder next to
this one. The skill's `SKILL.md` explains the helpers and the rules for a good
code map.

## The editor

The picture fills the page and the tools sit on the right. What you add is
purple, which says that you drew it and nothing more; orange, green and red
mean "look here", "add" and "remove". Arrow and Box are dragged into place,
Text is clicked into place, Freehand is for everything else. Versions and
Save are at the bottom.

By default the page loads the draw.io editor from embed.diagrams.net. The
picture itself stays on your machine; it is passed to the editor inside the
browser. To work fully offline, point the tool at a copy of the draw.io web
app (the folder `src/main/webapp` of https://github.com/jgraph/drawio):

    codemap.py put picture.drawio --editor-dir /path/to/drawio/src/main/webapp

## Status

Early, and in use. It has been through real rounds on real code, on a laptop
and from a phone, and each round changed it. Expect it to keep changing.

The marks in the story above were drawn with a scripted browser, using the
editor's own freehand pen.

## License

MIT. See [LICENSE](LICENSE). draw.io is a separate project under the Apache
2.0 license and is not included here.
