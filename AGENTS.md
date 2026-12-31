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

Open every pull request against `main`, even when it builds on another unmerged PR. Branch from the earlier branch so the code is there; stacking is fine, waiting for each PR to merge is not. Do not use a feature branch as a PR's base, because merging into it does not put the change on `main`, unless the user asks for a different base. After the user says a PR is merged, confirm the change is on `origin/main` before moving on.

Write PR titles, descriptions, commit messages and branch names for a reviewer reading them later, who does not know where the change fell in the sequence of work. Say what changed and why, and leave out "step 3/7" and "stacked on #NN", unless the user asks for them. Put workflow notes, such as which PR to merge first, in the reply to the user.

Keep short-term plans in a file under `plans/`, not in GitHub issues or the notebook, unless the notebook already has a TODO list for that work, or the user asks for notebook tracking or an issue. The notebook TODO list is for larger projects with external work, such as a FOIA request still to be filed.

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
- Content that belongs to one city (its policies, contract comparison, asks, council artifacts) goes in cells tagged `per-city`. A clone rewrites or removes every `per-city` cell and edits nothing else. The blog post, presentation, flyer and cheat sheet (the `report_internal` cells from "Internal: Blog Post" on) are also one city's.
- A fact the text asserts comes from the data, not from typing. If it can go stale, add a guard check.
- Each narrative section has a calculation cell, a `markdown-template` cell, and a one-line display cell, in that order. Group the calculations under an "Internal: ..." heading tagged `report_internal`.
- A heading used in both the report and the guide is one cell tagged for both. Do not number sections; refer to a section by its quoted title.
- Keep the notebook readable as a plain notebook. Do not hide wording or structure in config registries.
- When the same code appears in more than one notebook (for example a chart function), move it into the library with a test, so a fix is made once.
- Moving a section renumbers figures and tables, so treat it as a step that changes the output, with its own commit. Check a change that should not alter the output with `poe snapshot repeat` (add `--report <id>` for one report) from a clean commit, and report every difference from the accepted snapshot, including blank-line-only ones. Ask the user before accepting. Skip the run for changes that cannot affect the output (docs, tests, plans). For quick iteration while writing, `poe execute --output-root <a folder of your own> --report <id>` is fine, and `poe compare-exports` compares two such runs; never compare against the report's own exports, which plain `poe execute` replaces, and always pass `--report` and `--output-root`.

# Worktrees
## Setting up a worktree
Run these from the worktree's `code/` root before you commit or push from it. Each worktree needs its own environment: the commit and push hooks run `poetry run poe ...`, and without the worktree's own environment Poetry creates an empty one and the hook fails with "Command not found: poe".

1. `unset VIRTUAL_ENV`, so Poetry does not reuse another checkout's environment.
2. `poetry sync`
3. `poetry run poe setup`
4. `poetry run poe verify`

## Setting up a worktree for VS Code
When asked to set up your worktree for VS Code, first set it up as above, then run these from the worktree's `code/` root:

1. `poetry run poe vscode`
2. For each notebook the user is working on (ask if unclear), create the `.ipynb` only if it is missing, since an existing one may hold unsaved work: `poetry run jupytext --to ipynb <city>_flock_data_analysis.py`.

Then tell the user what is left to do in VS Code: open the worktree folder, run "Python: Select Interpreter" with the path `poe vscode` printed, run "Developer: Reload Window", and pick the same interpreter as the notebook kernel.

## Removing a worktree
- Remove a worktree with `poetry run poe worktree-remove NAME` from the main checkout, never with a bare `git worktree remove`: Poetry keeps one virtualenv per worktree in `~/Library/Caches/pypoetry/virtualenvs`, which Git leaves behind and which fills the disk. Run it from outside the worktree. It refuses uncommitted changes (`--force` overrides) and keeps the branch; add `--delete-branch` once the PR is merged. Git-ignored files in the worktree (`.venv`, caches, local config) are deleted with it. A locked worktree (Claude sessions lock theirs) must be unlocked first with `git worktree unlock PATH`; the command never unlocks or double-forces. A detached HEAD needs `--force` unless its commit is on a local or remote branch. It refuses a worktree with no `pyproject.toml` of its own, because Poetry would then act on the main checkout's environment; remove that one by hand.
- Remove every worktree you create with this command when you are done with it.
- A worktree folder deleted any other way leaves an orphan environment named `flock-data-<hash>-py3.14` in that folder; delete it by hand when no worktree uses it. If Git still lists the deleted folder, the command says so: run `git worktree prune` and delete the orphan environment by hand. A locked entry is reported as locked first, because `git worktree prune` skips it: unlock it, then run the command again.
