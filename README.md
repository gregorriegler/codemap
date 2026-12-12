# codemap

Talk about code through a picture. Claude draws a draw.io picture, you edit it
in the draw.io editor in your browser, and Claude reads back what you changed.
Every save, yours or Claude's, becomes a new numbered version that is never
overwritten.

Needs Python 3.8 or newer. Nothing else to install.

## Install as a Claude Code skill

    git clone https://github.com/gregorriegler/codemap
    mkdir -p ~/.claude/skills
    ln -s "$PWD/codemap/skills/codemap" ~/.claude/skills/codemap

Then, in any project, ask Claude Code to "draw" or "map" some part of the code,
or type `/codemap`. Claude draws, the editor opens in your browser, you edit
and save, and Claude sees what you changed.

## Commands

The tool is `skills/codemap/scripts/codemap.py`. Called `codemap.py` below.

    python3 codemap.py put picture.drawio -m "first draft"
        Adds the picture as the next version (.codemap/v001.drawio, v002, ...),
        starts a small local server and opens the editor in your browser.
        A tab that is already open switches to the new version by itself.

    python3 codemap.py wait
        Blocks until you press Save in the editor. Then prints the new
        version's file, a PNG of it, and what changed in plain words:
        added, removed, moved, relabeled, reconnected.

    python3 codemap.py diff 1 3      what changed between two versions
    python3 codemap.py log           list all versions
    python3 codemap.py open          open the editor again
    python3 codemap.py stop          stop the local server

## Drawing helpers

`skills/codemap/scripts/draw.py` has helpers for a first draft: code box,
plain box, class box, area, arrow and save. The skill's SKILL.md shows how they are used.

## The editor

By default the page loads the draw.io editor from embed.diagrams.net. The
picture itself stays on your machine; it is passed to the editor inside the
browser. To work fully offline, point the tool at a copy of the draw.io web
app (the folder `src/main/webapp` of https://github.com/jgraph/drawio):

    python3 codemap.py put picture.drawio --editor-dir /path/to/drawio/src/main/webapp

## Examples

`examples/` has four picture scripts for https://github.com/gregorriegler/simple-agent,
expected in a folder next to this one: aligned lists, class boxes mixed with code, a sequence, and a refactoring as a flip book.
