# codemap

Talk about code through a picture. Claude draws a draw.io picture, you edit it
in the draw.io editor in your browser, and Claude reads back what you changed.
Every save, yours or Claude's, becomes a new numbered version that is never
overwritten.

Needs Python 3.8 or newer. Nothing to install.

## Commands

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

## For Claude Code

Put this in the project's CLAUDE.md:

    To discuss a design with me, draw it as an uncompressed .drawio file, then run
    `python3 codemap.py put <file> -m "<note>"` and `python3 codemap.py wait`.
    When wait returns, read the change list and look at the PNG it names.
    To answer, copy my latest version, edit that copy (keep my cell ids and
    positions), and put it again. Repeat until I say we agree.

## The editor

By default the page loads the draw.io editor from embed.diagrams.net. The
picture itself stays on your machine; it is passed to the editor inside the
browser. To work fully offline, point the tool at a copy of the draw.io web
app (the folder `src/main/webapp` of https://github.com/jgraph/drawio):

    python3 codemap.py put picture.drawio --editor-dir /path/to/drawio/src/main/webapp
