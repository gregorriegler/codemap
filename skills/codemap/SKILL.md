---
name: codemap
description: Discuss code design with the user through an editable picture. Use when the user wants to see, sketch, or agree on the structure of code (objects, roles, dependencies, flows, a design problem, a target design), or says "draw it", "show me", "map this", or "codemap".
---

# codemap: talk about code through a picture

You draw a draw.io picture of the code. The user edits it in the draw.io editor
in their browser and saves. You read what they changed and answer with a new
picture. Repeat until you both agree. Every save, yours or theirs, becomes a
new numbered version that is never overwritten.

The tool is `scripts/codemap.py`, next to this file. It needs Python 3.8+ and
nothing else. Run it from the root of the user's project, so versions land in
`.codemap/` there. Below, `codemap` means `python3 <this skill's folder>/scripts/codemap.py`.

## The loop

1. Read the code that the user's question is about.
2. Write the picture as an uncompressed `.drawio` file (see "Drawing"). Write
   it to a scratch path, not into `.codemap/`.
3. `codemap put <file> -m "<one line on what this version shows>"`
   This stores the next version and opens the editor in the user's browser.
   A tab that is already open switches to the new version by itself.
4. Tell the user in one or two lines what the picture shows and that you are
   waiting for their save. Then run `codemap wait --timeout 540`, with a shell
   timeout of at least 10 minutes. Exit code 3 means no save yet: run it again.
   If the user writes in the chat instead, answer them.
5. When `wait` returns, read its change list, then look at the PNG it names.
   Freehand strokes, strike-throughs and hand-drawn arrows only make sense in
   the PNG. Say back in plain words what you understood from their changes.
6. To answer with a picture, copy their latest version file, edit the copy,
   and `put` it again. Keep their cell ids, positions and sizes. Do not
   regenerate the layout: they arranged it on purpose.
7. When you agree, the last version is the reference. Use it as the target
   for a refactor, or put its PNG into a specification.

Other commands: `codemap log`, `codemap diff <old> <new>`, `codemap open`,
`codemap stop`. Never edit or delete files in `.codemap/`.

## What to draw

The goal is that the user sees the design for themselves. Show what exists.
Do not label things as good or bad.

- Draw the shape of the question, not the whole system. Leave out everything
  that does not bear on it.
- Show whole objects with their role in one line. Do not show a lone method
  without the object it belongs to.
- An overarching area (a layer, a package, a bounded context) appears once, as
  one container that holds its objects.
- Prefer real code over summaries. When several places do a similar thing, put
  their code side by side and align matching lines row by row, leaving visible
  gaps where one place lacks a line the others have.
- Name files and line numbers in box headers so the user can find the code.
- Arrows carry meaning: label them, and use UML styles when they fit.
- Keep arrows short. No arrow may loop around the outside of the picture.
  Give parallel arrows their own lanes so they never overlap.

## Drawing

Write plain `mxGraphModel` XML inside `<mxfile><diagram>`, uncompressed. Give
every cell a stable, readable id.

- Area: `swimlane;startSize=26;html=1;` vertex. Objects inside use it as `parent`
  and positions relative to it.
- Object or code box: `rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=0;overflow=hidden;`
  with an HTML label: one header `<div>` (name in bold, role and file below),
  then one `<div style="height:20px;line-height:20px;white-space:pre;font-family:monospace">`
  per code line. Escape the label as an XML attribute.
- Code colors: wrap tokens in `<span style="color:...">`. Keywords `#cf222e`,
  builtins `#0550ae`, strings `#0a3069`, comments `#6e7781`, the names the
  picture is about `#8250df`. Use Pygments for tokens if it is installed.
- Arrows: `edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;` plus
  - call or use: `endArrow=open;`
  - depends on: `dashed=1;endArrow=open;`
  - inherits: `endArrow=block;endFill=0;endSize=14;`
  - implements: `dashed=1;endArrow=block;endFill=0;endSize=14;`
  - aggregation: `startArrow=diamondThin;startFill=0;startSize=14;endArrow=none;`
  - composition: `startArrow=diamondThin;startFill=1;startSize=14;endArrow=none;`
  Set `exitX/exitY/entryX/entryY` and add waypoints (`<Array as="points">`)
  when the default route would cross boxes or share a lane.
- Set `page="0"` on `mxGraphModel` for an endless canvas.

## The editor

By default the page loads the draw.io editor from embed.diagrams.net; the
picture stays on the user's machine. For offline use, pass
`--editor-dir <folder>` (or set `CODEMAP_EDITOR_DIR`) pointing at
`src/main/webapp` of a copy of https://github.com/jgraph/drawio.
