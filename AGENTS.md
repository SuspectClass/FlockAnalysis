# Code Design Principles
The notebook should contain all wording and design decisions, including basic layout, wording, photo captions, etc.  Libraries should contain reusable logic that can be unit tested.  In the future we will clone this notebook for other cities, and we should be able to modify the notebook for another city without having to edit the libraries.

Structure the notebook as literate programming. Use a heading to introduce each report topic, and keep its prose, calculations, charts, tables, and display cells together under that heading. Place Data and Methods Guide cells beside the calculations and outputs they explain, even when those cells are assembled into a separate document. Place source descriptions immediately before the cells that load those inputs. In the exported guide, assemble the tagged source descriptions before the methods, and retain notebook order within each group. Define shared input schemas once in the guide appendix, and refer to those definitions from the relevant sections. Put setup and calculations used by multiple sections in clearly labeled shared cells.

# Tone
This is an advocacy document, not a data science report. While it cannot be misleading, it does not need to spell out caveats and hedge against gaps in data or alternate interpretations.  Each caveat uses valuable time and column inches and detracts from the main point.  It is OK to add them in our internal notes or discuss them.

# Project collaboration preferences

Do not edit wording the user has written without their approval. This is especially important for report prose: do not rephrase, add hedging, qualifications, or new framing unless asked. When the user requests variables or placeholders in supplied wording, preserve the wording exactly and make only those substitutions.

When copying from the template, follow `docs/VENDORED_FEATURES.md` ("How to copy from the template").

The user edits the notebook while you work, so the working tree usually holds their uncommitted changes. Commit only your own changes: build the staged file as HEAD plus your edit and stage it by blob hash (`git hash-object -w`, then `git update-index --cacheinfo`). Do not use `git add -p` or zero-context patches (a zero-context patch once misplaced a blank line). Commit the user's edits only when they ask.

The user's editor can overwrite your edits to any line of the notebook, not only the TODO list. Before you report that a change or a tick is in place, check that it is still in the file.

# Notebook mechanics
- A plain markdown cell is not formatted, so `{VARS}` print literally. Anything that contains a variable must be a `markdown-template:<name>` cell plus a display cell.
- A markdown blockquote needs a blank line before it, or it runs into the paragraph above.
- A heading shared by the report and the guide must have the same level in both. Where the levels differ, use separate cells.
- Before moving or deleting cells, check which variables other cells use, so nothing breaks.
- Guard claims in the text with checks that raise an error when the data stops supporting them, so the text cannot go stale when the data changes.
- Make tables conditional on the data (for example `if count > 0`) so empty ones are not printed.

# Notebook organization
The notebook will be cloned for other cities, so keep it usable as a template.
- Report text never spells out a locality's name, county, state, numbers or dates. Use the locality variables (`LOCALITY_NAME`, `HOME_COUNTY`, `HOME_STATE` and so on) and computed values. Code names are generic (`local_`, `home_county_`), not a city's name.
- Content that belongs to one city (its policies, contract comparison, asks, council artifacts) goes in clearly marked per-city blocks. A clone replaces those blocks and edits nothing else.
- A fact the text asserts comes from the data, not from typing. If it can go stale, add a guard check.
- Each narrative section has a calculation cell, a `markdown-template` cell, and a one-line display cell, in that order. Group the calculations under an "Internal: ..." heading tagged `report_internal`.
- A heading used in both the report and the guide is one cell tagged for both. Do not number sections; refer to a section by its quoted title.
- Keep the notebook readable as a plain notebook. Do not hide wording or structure in config registries.
- When the same code appears in more than one notebook (for example a chart function), move it into the library with a test, so a fix is made once.
- Moving a section renumbers figures and tables, so treat it as a step that changes the output, with its own commit. Check an output-neutral refactor by running `poe execute-isolated` before and after and comparing the two runs with `poe compare-exports`. Never use `--in-place` for the comparison, and always pass `--report`.
