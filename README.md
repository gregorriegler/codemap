<p align="center"><img src="docs/logo.svg" width="120" alt="codemap logo"></p>

# codemap

See the design of code you do not know well, and talk about it with a coding
agent through a picture.

The agent can read a codebase far better than you can, but you are the one who
judges the design. So the agent does not tell you what is wrong. It reads the
code and draws a **code map**: a picture of what exists, with real code in
it and little else, so that you can see the design, and its problems, for
yourself.

The picture opens in the draw.io editor in your browser. You move a box,
rename something, delete something, or scribble on it, and save. The agent
sees what you changed and answers with a new picture. You talk through the
picture until you both mean the same thing. Then the picture is the target
for a refactoring, or goes into a specification.

Every save, yours or the agent's, becomes a new numbered version that is
never overwritten. You can step back and forward through them in the editor.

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
highlighted, the log file appears as the only place that hears about the
error, and a note says what that means for the caller.

![The agent's answer](docs/story-3-agent-answers.png)

You go on like this until the picture shows what you both mean.

## Why

A wall of text about code does not let you see a design. A picture does, if
it shows the right things and leaves out the rest. codemap is the loop around
that picture: the agent draws what exists, you react on the picture itself,
the agent redraws.

A code map is not a class diagram or a component diagram. It is drawn for one
question and may mix whatever that question needs: objects with their role,
real code with line numbers, UML arrows, lists side by side, a sequence, or
the steps of a refactoring.

## Install

Needs Python 3.8 or newer and a browser. Pygments is used for code colors if
it is installed; without it a simpler built-in colorer is used.

As a Claude Code skill:

    git clone https://github.com/gregorriegler/codemap
    mkdir -p ~/.claude/skills
    ln -s "$PWD/codemap/skills/codemap" ~/.claude/skills/codemap

Then, in any project, ask Claude Code to "draw" or "map" some part of the
code, or type `/codemap`.

## How the loop works

1. The agent reads the code and writes a short script that draws the picture.
2. `codemap.py put` stores it as the next version in `.codemap/` and opens
   the editor. A tab that is already open switches to the new version.
3. `codemap.py wait` blocks until you press Save.
4. On your save, the agent gets a list of what changed in plain words
   (added, removed, moved, renamed, reconnected) and a PNG of your version,
   so it also sees what you drew by hand.
5. The agent treats your version as a message. It changes its script and
   draws a clean new picture. Repeat.

The versions in `.codemap/`:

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
"Target". What a step touches is colored.

![One step of a refactoring](docs/refactoring-step.png)

**Folders as boxes in boxes.** Each file sits in the folder it lives in, and
the arrows show how the files relate across folders.

![Folders as nested areas](docs/folders.png)

**A file tree.** A few folders and files, enough to show the layout, with a
count of what was left out. A proposed layout shows what is new and what goes
away.

![A file tree, today and proposed](docs/file-tree.png)

**Aligned lists.** Similar places side by side, the same item on the same row,
a hatched gap where one place lacks it. Every row is the real line with its
line number.

![Aligned lists](docs/aligned-lists.png)

## Commands

The tool is `skills/codemap/scripts/codemap.py`.

    codemap.py put picture.drawio -m "note" --script draw_it.py
    codemap.py wait              block until the person saves, then report
    codemap.py diff 1 3          what changed between two versions
    codemap.py log               list all versions
    codemap.py open              open the editor again
    codemap.py stop              stop the local server

## Drawing helpers

`skills/codemap/scripts/draw.py` turns a short script into a draw.io file.

| Helper | What it makes |
| --- | --- |
| `p.cls(...)` | a UML class box |
| `p.code(...)` | a box with real code from a file, with line numbers |
| `p.box(...)` | an object with its name and role |
| `p.folder(...)` | a folder or package as an area; folders nest |
| `p.tree(...)` | a file tree with only the entries you pick |
| `p.area(...)` | a named container such as a layer or package |
| `p.arrow(...)` | uses, depends, inherits, implements, has, owns |
| `p.note(...)` | free text |
| `Sequence` | a sequence diagram with code attached to steps |
| `Book` | several pages in one file, for the steps of a refactoring |
| `p.aligned(...)` | a code box with one row per key, for side-by-side lists |

`examples/` has seven scripts that draw pictures of
https://github.com/gregorriegler/simple-agent, expected in a folder next to
this one. The skill's `SKILL.md` explains the helpers and the rules for a good
code map.

## The editor

By default the page loads the draw.io editor from embed.diagrams.net. The
picture itself stays on your machine; it is passed to the editor inside the
browser. To work fully offline, point the tool at a copy of the draw.io web
app (the folder `src/main/webapp` of https://github.com/jgraph/drawio):

    codemap.py put picture.drawio --editor-dir /path/to/drawio/src/main/webapp

## Status

Early. The loop was tested with a local copy of the draw.io editor and a
scripted browser; the marks in the story above were drawn that way, with the
editor's own freehand pen. It has not yet been used in a real Claude Code
session.

## License

MIT. See [LICENSE](LICENSE). draw.io is a separate project under the Apache
2.0 license and is not included here.
