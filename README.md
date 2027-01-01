# FlockData — Flock audit analysis

This project builds a story-driven Jupyter report about searches recorded in a police department's Flock audit exports. A network-audit row is treated as surveillance activity involving the department's shared Flock system whether or not a result was returned. The report distinguishes the department's own organization-audit rows from outside-agency network-audit rows and documents the limits of both.

Each city has its own notebook, `<city>_flock_data_analysis.py`, and its own reports in `config/reports.toml` (`<city>-analysis`, and `<city>-just-the-facts` for the version without owner commentary). In the commands below, `<city>` stands for the city's name in lower case: the same name in the report IDs, in the input folder `../data/<city>/` and in the notebook's `LOCALITY_DIR` setting, with hyphens in the IDs and folder names and underscores in the notebook's file name.

## What you can do

Run `poetry run poe` to list project tasks and their descriptions. The snapshot tool
is available as a task too: `poetry run poe snapshot help` lists its commands.

| I want to... | Run |
| --- | --- |
| Open the notebooks | `poetry run poe notebook` (`--report <report id>` for one) |
| Set up VS Code | `poetry run poe vscode` ([details](#using-vs-code)) |
| Review IJ articles for a project | `poetry run poe ij prepare --data-dir ../data/<city>`, review, then `ij import` and `ij export` |
| Run the report and refresh the standard outputs | `poetry run poe execute` |
| Run it into a folder of its own | `poetry run poe execute --output-root DIR` |
| Rebuild a report and publish it, checking first | `poetry run poe build-and-publish --to official-<city>-analysis` |
| Publish the sealed exports | `poetry run poe publications push --to official-<city>-analysis` ([details](#publishing-and-fetching-a-run)) |
| Fetch a published run | `poetry run poe publications pull --from official-<city>-analysis --to ../pulled/<city>` |
| Check lint, types, and unit tests | `poetry run poe check` |
| Capture and accept a first snapshot | `poetry run poe snapshot capture`, then `poetry run poe snapshot accept` |
| Compare a new run with the accepted snapshot | `poetry run poe snapshot repeat --open` |
| Compare or verify snapshots | `poetry run poe snapshot compare --open` or `poetry run poe snapshot verify` |
| Preview cleanup of old snapshots | `poetry run poe snapshot cleanup` |

`poetry run poe snapshot ...` and `poetry run notebook-baseline ...` invoke the
same snapshot CLI; this guide uses the `poe snapshot` form.

## Prerequisites

<a id="what-you-need"></a>

To use or develop this project, or to reproduce a published report on your own computer, install these first:

| Tool | What it is for | Install |
| --- | --- | --- |
| Python 3.11–3.14 (3.14 is the tested one) | runs the code. Reproducing a report needs only Python 3.9 or newer, for the script that sets it up | <https://www.python.org/downloads/> |
| git | fetches the code a report was made from | <https://git-scm.com/downloads> |
| Poetry 2.x | installs the exact Python packages from the lockfile into a private virtualenv | <https://python-poetry.org/docs/#installation> |
| pandoc | writes the report as Word and Markdown | <https://pandoc.org/installing.html> |

### Installing on Mac with Homebrew

```bash
brew install python git poetry pandoc
```

## Run the report

`poe execute`, `poe notebook` and `poe sync` act on every report in `config/reports.toml`;
add `--report <report id>` for one. Publishing has no default location: name one with `--to`, `--from` or `--at`, or
name a report with `--report`.

From `code/`, open the notebook:

```bash
poetry run poe notebook
```

To run the report and refresh the standard outputs, run:

```bash
poetry run poe execute
poetry run poe execute --report <city>-just-the-facts
```

The second is the same report without the owner commentary: `<city>-just-the-facts` is a report of its own in
`config/reports.toml` that shares the notebook and lists the one parameter that differs
(`INCLUDE_COMMENTARY = false`). This runs the tracked notebook source in a fresh kernel in a scratch area, the same way a
snapshot runs one report, and only if the run succeeds and its output is valid replaces the
files in the report's own folder (`../exports/<city>-analysis/`, or `../exports/<city>-just-the-facts/`) with the result and seals them (see
[The run manifest](#the-run-manifest)). A failed run leaves the earlier files exactly as
they were and marks their manifest `failed`; the executed notebook is kept in `failed-run/`.
Files in the folder that the run did not produce are left alone and make the manifest
`mixed`. It does not touch your interactive notebook: running cells in JupyterLab writes
into the same folder directly, so a sealed folder you then edit by hand is no longer one run's output.

For a one-off run that leaves the report's own folder alone, name a parent folder:

```bash
poetry run poe execute --output-root ../exports/runs/trial
poetry run poe execute --output-root ../exports/runs/trial --report <city>-just-the-facts
```

The report is written to `<DIR>/<report id>/`, sealed the same way, and replaces what an
earlier run wrote there. `failed-run/executed.ipynb` there is the notebook of a failed run.
`--input-root` reads a parallel input tree (containing `<city>/`, `derived/`, and support files):

```bash
poetry run poe execute --input-root ../redacted-data \
  --output-root ../exports/<city>-redacted-runs --report <city>-just-the-facts
```

Relative paths are resolved from `code/`. An output folder that holds the input tree, or lies inside it, is refused.
`--timeout` sets the per-cell timeout (default: `timeout` under `[snapshot]` in the config, else 60 seconds; the slowest
cell of a full run takes about 6). `--parameters` takes a JSON object of the notebook's parameters to change for this
run, `--no-git` skips the Git record, and `--no-lock-check` runs although the installed packages differ from
`poetry.lock`. `--kernel-name` (or `FLOCK_PAPERMILL_KERNEL`) names an installed kernel, which must use the current
project environment; without it a kernel is written for the run. Missing inputs, kernel, or Pandoc fail explicitly.
Runs read saved local inputs without refreshing them; input bytes and live package source are not frozen snapshots by
this command.

`poe clean-exports --report <report id>` deletes that report's exports folder.

For interactive work, save and synchronize edits deliberately with
`poetry run poe sync`, then run all cells from top to bottom in a fresh kernel.
The final cell previews the resolved executive summary and automatically writes
the Markdown and DOCX to `../exports/<city>-analysis/` using displays collected from
the current run. A full interactive run does not require an extra export command.
The notebook writes a two-page HTML/CSS flyer to
`../exports/<city>-analysis/<City>_Flock_Flyer_HTML/`. Its wording, page composition,
image placement, and styling are configured in the `Two-Page Flyer (HTML + CSS)`
section of the notebook.
An automated run writes the same files from the same cell, in the run's own exports folder, and the runner seals
them. Nothing builds a report from a saved notebook afterwards: the report is whatever the run displayed, and a run
whose notebook ends without writing it fails and says so.

The commentary lives in visible Markdown template cells; `{variable}` values
are expanded into report outputs. The notebook's tagged parameter cell holds every default
(`INCLUDE_COMMENTARY=True`, `REPRODUCE_PUBLICATION=''`, `INPUT_DIR='../data'`,
`OUTPUT_DIR='../exports/<city>-analysis'`, `TEMPLATE_NOTEBOOK_PATH=''`) as literals only.
A report in `config/reports.toml` lists only the parameters it changes, and a name the
notebook does not have is an error. A run supplies `INPUT_DIR`, `OUTPUT_DIR` and
`TEMPLATE_NOTEBOOK_PATH` itself, so a report cannot set them: its folders are its `input_root`
and `output_dir`. `TEMPLATE_NOTEBOOK_PATH=''` defaults to the saved interactive notebook; automated
runs inject their materialized source so template edits in another notebook
cannot affect the run. Derived paths and setup run after Papermill injects overrides.

Each analytical section now calculates its own named results. The executive summary's editable template stays at the top, and its resolved preview appears in the final cell after those results exist. Export places that resolved text at the top of the report. Rerun finalization after changing a section's results; save the notebook text before rendering templates. The final cell also persists the resolved summary for later CLI export, so the CLI does not need the kernel's variables. Supporting audit queries occupy an internal appendix, and the selected analytical exports are written at finalization.

## The run manifest

Every run of the report ends by sealing its exports with a `manifest.json`: `poe execute`
and each report of a snapshot capture (so a capture's per-report
`exports/` folder is a sealed folder too). It records how that folder was generated,
which is what lets someone judge whether it can be reproduced and whether it is one run's
output. A folder you fill by running cells in JupyterLab has no manifest and makes no claim.

| To answer | Look at |
| --- | --- |
| Which code made it? | `git.commit`, `git.clean` and `git.changed_files` (names only). The run is reproducible from the commit alone only when the tree was clean. |
| In which environment? | `lock_sha256`, `environment_matches_lock`, `python`, `pandoc`. A run refuses to start or seal if the installed packages differ from `poetry.lock`, so, for a clean tree, the lockfile at `git.commit` (its hash is `lock_sha256`) is the list of what ran. |
| With which settings? | `parameters`: the settings of the run (the notebook's defaults as the report changed them; today `INCLUDE_COMMENTARY`, so each run is the commentary version or `<city>-just-the-facts`) and the `report_id` that made it, the same values the run injected into the notebook. |
| From which data? | `inputs`: a hash for each file the notebook read (it asks for each through `InputFiles`, which records it as the notebook runs; a file it opens any other way is not recorded). `unredacted_inputs` lists any that sit under a directory marked `.unredacted`. |
| What did it produce? | `artifacts`: a hash for every file in the folder. |
| Is the folder still one run's output? | `status`: `complete` when a run sealed its own exports (a run refuses to start unless its exports are empty); `mixed` once something else wrote into the folder (a re-export, `misuse-workflow`, the article-review files) or `poe execute` found files it did not produce; `failed` if the last run failed (the files are then from an earlier run). Treat only `complete` as one run's output. It cannot be kept true after it is written (a notebook cell run in JupyterLab writes into the folder without telling anyone), so `poe execute` checks the folder against the manifest after copying into it; anything else that relies on a manifest should check the folder again (`flock.seal.check_folder`). |

`poe execute` runs the notebook through the same code as a snapshot (`execute_run`), so a
sealed folder and a snapshot of the same report come from one path. `poe execute` publishes
into the exports folder only after the run has succeeded. Its manifest is marked `failed`
just before the files are replaced and sealed again afterwards, so an error, an interrupt or
a kill in between cannot leave a manifest that says `complete` over half-new files. The manifest holds no absolute paths and
is replaced whole, never half-written.

The manifest code is the template's run-manifest feature
([docs/VENDORED_FEATURES.md](docs/VENDORED_FEATURES.md)).

## Publishing and fetching a run

`poe build-and-publish --to <location>` does the cycle in one command, with every check it has turned on. It checks the location, the Git tree, the installed packages and the Google sign-in, and runs the report into its exports folder (replaced only if the run succeeds). It then compares the result with what is published now (review saved under `../exports/reviews/`) and asks before going on if the files differ, or are identical but made from a different commit or inputs; if nothing changed, nothing is pushed. It publishes the input data to the location's `data` location (asking first), pushes the report, verifies the location, then pulls the publication back, downloads the input data it names, reruns the report on that data and compares, without moving your checkout.

| Option | Effect |
|---|---|
| `--no-compare-published` | Publish without comparing with the current publication |
| `--no-push-data` | Do not publish input data; check instead that the published data holds the run's inputs, and ask if not |
| `--no-check-reproduce` | Do not rerun the publication |
| `--allow-extra-files` | Publish although the exports folder has files the run did not record (they are not sent) |
| `--all` | Every report with a `guide_location`, one at a time, each published there |
| `--report ID` (repeated) | These reports, one at a time |
| `--skip-report ID` | With `--all`, leave this one out (repeatable) |
| `--yes` | Ask nothing, still print every result, and publish even if nothing changed |
| `--output-root DIR` | Build into `DIR/<report id>` and publish from there, leaving the report's exports alone |
| `--skip-build` | Publish what is already built, without running the report |
| `--dry-run` | Make the first checks and print the steps |

If one of several reports fails or is declined, the rest are not started and the command to continue is printed. Give each report its own data location; sharing one is warned about.

What the commands print is the same everywhere: progress first, then a closing block of `Label: value` lines with
absolute folders, so the last thing on screen is the result. A report's **exports** are the sealed folder a run
writes (the one with `manifest.json`), and whatever is printed after `Exports:`
is exactly the folder to give to `publications push --from`, `compare-exports`, `reproduce` or `publications verify`.
`poe publications pull` prints `Exports:` too, and `poe data push`/`pull` print `Data:` (the input folder) and
`Location:`. `compare-exports`, `reproduce` and the bootstrap script end with the two exports folders and a `Result:` of
`identical`, or how many files differ.

`poe publications push` publishes the report's sealed exports folder (its `output_dir`, such as
`../exports/<city>-analysis`, or `--from DIR`) to a location, and `poe publications pull` fetches a published folder
back. After `poe execute --output-root DIR`, name the run's exports with `--from DIR/<report id>`; a push does not
look there by itself. The commands come from [CivicNotebookTools](https://github.com/SuspectClass/CivicNotebookTools). Locations are named in
`config/reports.toml`: a folder (or a Google Drive folder; other hosts are planned) and a mode (`update` or `new`).

```toml
[locations.official-<city>-analysis]
url = "../published/official-<city>-analysis"        # a folder, or gdrive:<folder id>
mode = "update"                      # the same folder every time; each push adds versions
report = "<city>-analysis"           # the one report published here

[locations.releases]
url = "../published/releases"
mode = "new"                         # every push creates <report id>-<time>/ under url
```

`config/reports.local.toml` (not tracked; a worktree without its own copy uses the main checkout's) adds or overrides locations, so personal paths and
folder ids stay out of the repository. A relative folder that starts with `..` is measured from the main checkout, so
worktrees share it; any other relative folder is measured from the current checkout. There is no default location:
name one with `--to`, `--from` or `--at`, or name a report with `--report`. A `[storage] default` or `data_default`
setting is refused. Each report has its own exports folder, so publish each
to its own location: `poe execute` then `poe publications push --to official-<city>-analysis`, and
`poe execute --report <city>-just-the-facts` then `poe publications push --report <city>-just-the-facts --to official-<city>-just-the-facts`.

```bash
poetry run poe publications push --report <city>-analysis   # the location that declares this report
poetry run poe publications list --at official-<city>-analysis          # its publications, newest first
poetry run poe publications verify --at official-<city>-analysis        # check it against its publication.json
poetry run poe publications reserve --to drive            # create the empty publication a guide's link can name
poetry run poe publications rollback v1 --at official-<city>-analysis    # a version from list, or the start of its date
poetry run poe publications pull --from official-<city>-analysis --to ../pulled/<city>
poetry run poe publications snapshots --at releases     # a "new" location's snapshot folders, newest first
poetry run poe publications pull --from releases --snapshot <name> --to ../pulled/<city>
```

`list`, `verify` and `pull` also take `--snapshot <name>` for a `new` location (without it, the newest
snapshot). `snapshots` and `--snapshot` refuse a location that is updated in place, and `rollback`
refuses a `new` location, since a snapshot is never changed. `verify` also names files in the location
that the publication does not list; they do not make it fail.

A push publishes only the files the folder's `manifest.json` lists, and the manifest itself,
unchanged, at the same paths. It reads the folder again first and refuses (publishing nothing,
and creating nothing at the location) if:

- the status is not `complete`, or the environment did not match `poetry.lock`;
- a listed file is missing, has changed since the manifest hashed it, or is a symlink;
- the run read inputs from a directory marked `.unredacted`, or the manifest holds an absolute path;
- the run was made from an unclean Git tree (`--allow-dirty` overrides this one).

Publishing the same content again creates no new versions; an update writes only what changed and
keeps the same ids, so links stay stable. `publication.json` is written last and records each file's
version and hash. A rollback restores an earlier publication from the location's version history as
new versions, never by rewriting history, and changes nothing if a needed version is gone. `publications pull`
checks every file against the publication before writing any of them, into a new or empty folder.

### Google Drive

A location whose `url` is `gdrive:<folder id>` (or a `drive.google.com/.../folders/<id>`
link) works like a local folder for every `poe publications` command.
Put it in `config/reports.local.toml` so the folder id stays out of the repository. Once, with
`poetry install --with storage`, save your own OAuth client (type "Desktop app") as
`~/.config/notebook-project/google_client.json` and run `poetry run poe gdrive-login`, which opens a browser to
approve read-only access and saves a token beside the client file. Publishing needs
`poetry run poe gdrive-login --write` instead (full Drive access: Google has no narrower permission that
can update existing files). A push to Drive updates files in place, so each keeps its id and link and gains a
Drive revision; unchanged files are not uploaded again, and every version is marked keep-forever (Drive
otherwise expires old revisions after about 30 days; `--no-pin` leaves that to Drive). A Google Docs file
in the folder is listed but cannot be read or replaced; Drive can hold two items with one name in a
folder, and that is an error here.

The sign-in folder moved: it is `~/.config/notebook-project` (`NOTEBOOK_PROJECT_CONFIG_DIR` changes it), shared by
your notebook projects. Put the client and the saved sign-in there, or sign in again. Older commits of this repository
still use `~/.config/FlockData`, so keep that folder to run them.

Every file a push writes to a Google Drive location is locked against edits (Drive's lock icon), so opening a published
file in Google Docs and typing in it cannot change it; a push or a rollback unlocks it as needed. `publications unlock`
allows edits by hand and `publications lock` locks again, or locks a publication made without locks; `verify` names
files that are not locked. If Drive refuses to lock a file, the push stops and says so; to publish to such a location
without locks, give it `lock = false` next to its `url`.

To make the OAuth client (Google renames these pages from time to time, and there is no API for the last steps):

1. In [Google Cloud Console](https://console.cloud.google.com/), create or choose a project.
2. Enable the **Google Drive API** for it (APIs & Services, Library).
3. Set up the **OAuth consent screen** (External, or Internal on a Workspace account) and add yourself as a test
   user. While the app is in Testing, Google warns that it is unverified and the sign-in expires after 7 days; run
   `gdrive-login` again.
4. Credentials, Create credentials, **OAuth client ID**, application type **Desktop app**; download the JSON and save
   it at `~/.config/notebook-project/google_client.json`.
5. `poetry run poe gdrive-login --write` opens a browser to approve access.

The commands print these steps when the client or the libraries are missing.

**Input data.** `poe data push` publishes the input files a run read (the files its manifest names, at the same
relative paths under `../data`; `--from` names another run's exports folder, the default is the report's own) to a location, and `poe data pull` fetches them
into a new or empty folder (default `../data`) with every file checked against its sha256. A rerun can then check
them against a published run's manifest. Name the location with `data = "<name>"` on the report's location (and define
it under `[locations]`, in `config/reports.local.toml` if it is a Drive folder), or pass `--to` / `--from`. An input the
report's `input_sources` table records as a `link` is not uploaded: the publication keeps its URL, and a pull downloads
it from there. Such a run must list the table among its inputs. Data under a
folder marked `.unredacted` is never published, and a push shows the file count and size and asks first (`--yes`
skips the question; `--dry-run` lists what would be uploaded and writes nothing). Republishing uploads only the files that changed, and the location must be updated in place
(`mode = "update"`). A location of runs can name where their data is with `data = "source-data"`; `poe publications
push` then records that location and its data record in `publication.json`, and refuses if nothing has been published
there.

If an input has been corrected since a run was published, the current data no longer matches that run's
manifest. `poe data pull --for-publication ../pulled/<city>` fetches the version of the data that the pulled
publication's manifest names (the newest version that holds every input at the hash the manifest records, or an
error naming the inputs that differ); `--version` takes an earlier version or the start of its date, as
`poe publications pull --version` does.

## Comparing two runs

`poe compare-exports BASELINE [CANDIDATE]` compares two sealed exports folders, for example a
published run you pulled and a rerun of it. `CANDIDATE` defaults to the baseline's report's own exports folder (its
`output_dir`).

```bash
poetry run poe compare-exports ../pulled/<city>
poetry run poe compare-exports ../pulled/<city> ../exports/runs/<run>/exports --review review.html
```

The files are compared with the snapshot tool's engine: Word and PowerPoint files by their content
(their creation times are ignored), TSV files without regard to row order, images by pixels, and
`manifest.json` by what was asked of the run. Above the file comparison the report says what the
two runs were made from (code commit, lockfile, inputs, settings, python, pandoc)
and names what differs, but that does not decide the files: the result is "identical" or
"differ" by the files alone, and the exit status is 0 or 1 accordingly (2 if a folder is not
sealed). `--review` writes the snapshot tool's HTML review of any differences.

## Checking that a published run reproduces

Someone who pulls a published run can rerun it from the code and lockfile it names and see for
themselves that the outputs are the same, with three commands:

```bash
poetry run poe publications pull --from official-<city>-analysis --to ../pulled/<city>   # the published run
poetry run poe checkout-run ../pulled/<city>                # the commit and lockfile its manifest names
poetry run poe reproduce ../pulled/<city>                   # rerun with its settings, then compare
```

`checkout-run` moves this checkout to the commit in the run's `manifest.json` (a detached `HEAD`;
`git switch -` returns), fetching it from `origin` if it is not here, and runs `poetry install` so the
environment is the one the run's lockfile describes. Only if installed packages still disagree with the lockfile
does it run `poetry sync`, which also removes anything else installed, such as the optional redaction group
(`poetry install --with redaction` puts it back). It refuses if the working
tree has uncommitted changes. `reproduce` then checks the checkout against the manifest (commit, clean tree, lockfile,
an environment that matches it, and inputs with the same hashes) and stops, naming what is wrong
and the command that fixes it, if any of it differs, because a rerun from anything else proves
nothing (`--force` reruns anyway and lets the comparison show what differed). It reruns the report
with the manifest's own settings (what `poe execute` does, into a new temporary folder) and compares the
rerun's sealed exports with the pulled ones as `poe compare-exports` does: exit status 0 and `Result:` `identical`
when they match. After an identical result the rerun is deleted, unless `--keep` is given. `--review review.html`
writes the HTML review of any differences.

The inputs are not part of what is published. If the pulled publication says where its input data is published,
`reproduce` downloads the version matching the run and reads that (and deletes it with the rerun); otherwise the
inputs have to be in place first, with the same contents (`reproduce` says which differ). `--input-root FOLDER`
reads them there instead. The commands exist at the published commit only if that
commit is recent enough to contain them.

### From nothing, with one command

You need the [prerequisites](#prerequisites) installed; the script checks for them first, names any that are
missing, and installs no Python packages itself (Poetry does that, from the lockfile).

`poe publications push` prints a line that reproduces what it just published, for a folder on Google Drive or on this
computer, a shared drive or a USB stick:

```bash
curl -fsSL 'https://raw.githubusercontent.com/SuspectClass/FlockAnalysis/<ref>/scripts/bootstrap.sh' | sh -s -- <ref> '<publication>'
```

`<ref>` is the commit of this repository the line was printed from (the guide uses a tag), and `<publication>` is the
Drive id of `publication.json`, or its `file:///…/publication.json` URL for a folder on a computer. Both scripts are
in this repository, so the address names where the code comes from: `scripts/bootstrap.sh` checks Python is installed,
then fetches `scripts/bootstrap.py` at the same ref and runs it. The code is always cloned from this repository,
whatever the publication says. A Drive folder has to be shared with "anyone with the link" (or read with a token, below).

The script downloads the publication (every file checked against `publication.json`), clones the repository at the
commit the manifest names, runs `poetry sync`, downloads the input files the manifest lists (from the data location the
publication names with `data = "source-data"`, each checked against the manifest's hash), and runs `poe reproduce`.
Everything goes in one new folder, by default `./reproduce-<run id>` in the folder you ran it from: the published
run, the input data, a clone of the code, and Poetry's virtualenv (`code/.venv`) and download cache (`.cache/poetry`).
The script says how much it downloads before it starts each part, and the first run takes several minutes. Add
`--into ~/flock-check --no-run` after the publication to choose the folder and stop after the setup. Other tools
may still keep small caches in your home folder (pip, matplotlib's fonts), and a `POETRY_VIRTUALENVS_IN_PROJECT` or
`POETRY_CACHE_DIR` you have already set wins over the script's. At the end it prints the published and rerun exports
folders and a `Result:`: `identical` means the rerun produced the same outputs as the published report. If the published data has been corrected since the run, it says so: the earlier version needs a Google
sign-in (`poe data pull --for-publication`).

`poe publications push` checks, after it prints the line, whether the line will work for someone else, and ends with
a `Warning:` for each thing that would stop it: GitHub does not serve the script (the repository is private or the
commit is not pushed), the published data cannot be fetched without a Google sign-in (their folder is not shared with
"anyone with the link"), the commit the run was made from is not on a remote branch you have fetched (so the clone
cannot check it out), the run read input files but no data is published for it (publish them with `poe data push`, and name that
location with `data = "<name>"` on the one the report is published to), or the published data lacks an input the run
used or holds another version of it. None of them stops the push.

### One location per report

A location holds one report's publication. With several reports, give each its own locations and
say which report each holds. A location updated in place (`mode = "update"`) must declare `report`, or
it is refused; a `new` location and a data location need none:

```toml
[reports.novi-analysis]
guide_location = "official-novi-analysis"      # what this report's guide tells readers to reproduce

[locations.official-novi-analysis]
url = "../published/official-novi-analysis"
report = "novi-analysis"
```

(`[reports.novi-analysis]` here stands for the report's existing table.) A command that names a
location then needs no `--report`, and one that names only `--report` uses the one location that
declares it (if several do, name one). A `--report` that disagrees with the location
is refused, as is a push over a publication of another report, or a `guide_location` that holds one.

#### A folder that already has links out

Someone may already hold a link to a file in the folder you publish to, and file names can change between versions of
a report. Two settings on a location, best kept in `config/reports.local.toml` because they describe one Drive folder's
history, deal with that:

```toml
[locations.novi-report]
ignore = ["Novi_Flock_Flyer.pdf", "Novi_Flock_Flyer.docx"]              # in the folder, not ours: never reported as left over
copies = { "Novi_Flock_Analysis_Draft.docx" = "Novi_Flock_Analysis.docx" }  # extra name = published file it copies
```

A push writes each published file under its own name, and again under each extra name in `copies`, as an update of
the same Drive file, so a link to the old name shows the current version. A copy is only a convenience: it is not in
`publication.json`, is not verified or rolled back, and a pulled run does not contain it. A name in `copies` may not be
a published file, and the file it copies must be in the run, or the push is refused before anything is written. To keep
a link to a file whose name changed, rename the file in Drive (its id and link stay) so the push finds it by the new name.

#### Rename a report or move its publication

To **move** a publication, change the location's `url` (or add a location and point `guide_location`
at it), run the report and push. The old publication stays where it was, and reproduce lines already
handed out still point at it. A new Google Drive location needs `publications reserve` before the run.

To **rename** a report, change its table name `[reports.<id>]` and the `report =` of its locations,
commit, run it, and push once with the earlier id:

```bash
poetry run poe publications --report new-id push --replaces old-id
```

The publication keeps its address, so reproduce lines already handed out now reproduce the renamed
report; `publications rollback` restores the earlier one. Also:

- A `new` location lists only snapshots named for the current id. Pull an earlier one by giving its
  folder to `--from`.
- A reservation is recorded under the report id: run `publications reserve` again.
- `exports/old-id/` is left behind; delete it by hand.
- Snapshot comparisons show the old id removed and the new one added: check, then accept a new capture.

### Adding a reproducibility check to the guide

The Data and Methods guide can carry the one-line rerun for the live publication, so a reader of the report has it
in hand. Add `guide_location` to the report's table in `config/reports.toml`. Its value is the name of a location defined in `config/reports.toml` or in that same file under
`[locations.<name>]`, as in [Publishing and fetching a run](#publishing-and-fetching-a-run). It can be a location
that is updated in place (mode `update`, the live publication) or one that makes a snapshot per push (mode `new`,
[below](#a-snapshots-own-check)):

```toml
[reports.novi-analysis]
guide_location = "drive"   # added to the report's existing table
```

There is no project-wide default: a report with no `guide_location` gets no Reproducibility section, and a
`[storage] guide_location` is refused, so no guide can name another report's publication. To point a report elsewhere on
one computer, repeat its table with only `guide_location` in `config/reports.local.toml`; nothing
else of a report can be changed there. A location that declares `report` can only be the guide
location of that report.

`guide_location` only says where to look up the publication's address; the address is not committed because it is
particular to your storage. A run looks it up before it starts and hands it to the notebook as the report parameter
`REPRODUCE_PUBLICATION`, which is recorded in the manifest. The guide then gains a "Reproducibility check" section.
Without `guide_location` the section is left out, and `poe reproduce` rebuilds the guide from the manifest's recorded
value, not from the setting. The line names the script by the tag `reproduce-v1`, so the guide's text does not change
when the code does.

When `scripts/bootstrap.sh` or `scripts/bootstrap.py` changes, a reader of the guide gets the change only through a
new tag: make the next one (`reproduce-v2`), point `GUIDE_REPRODUCE_REF` in the notebook at it, and never move a tag a
published guide uses. Readers of older guides keep the script their guide named.

On Google Drive a file's address exists only once the file does, so reserve it once, before the first run:

```bash
poetry run poe publications reserve --to drive
```

That creates an empty `publication.json` in the folder and prints its address; the first `poe publications push`
fills it in under the same address. Reserving again, or after publishing, changes nothing. A folder on this computer
needs no reserving (its address is known in advance), so `reserve` there only says so. If the location has nothing
published or reserved, the run stops before it starts and says to reserve it. A push warns if the guide names a
different publication from the one it just wrote.

#### A snapshot's own check

A snapshot is a new folder per push, so its address does not exist until the push. To let a snapshot's guide name
itself, reserve the folder first. Say where reservations are recorded, in `config/reports.local.toml` (a TOML file, kept
outside the repository, measured as a location folder is):

```toml
[storage]
guide_location = "drive-snapshots"
reservations_file = "../published/reservations.toml"
```

```bash
poetry run poe publications reserve --to drive-snapshots
```

That makes an empty folder (`reserved-<time>` on Google Drive, `<report id>-<time>` on a computer) and records it in the
file under the report and the location, as `[reservations."<report id>"."<location>"]`. The next run puts the
reserved publication in its guide. `poe publications push --to drive-snapshots` then publishes into that folder, because
the run's guide names it, and renames it `<report id>-<time>`; the address in the guide keeps working. A reservation
serves one snapshot: when it has been used, the next run stops before it starts and says to reserve another, and
pushing a second run made with the same reservation is refused. Runs do not use up a reservation; only a push does.

### A folder that is not shared publicly

If the script says "Google asked for a sign-in", the folder is not shared with "anyone with the link". Its owner can
share it that way, or you can read it with your own Google account if it can open the folder. In a clone of the
repository, run `poetry install --with storage` and `poetry run poe gdrive-login` once. Then `poe gdrive-token` prints
an access token for that account. Set `GOOGLE_ACCESS_TOKEN` and run the same line (the script uses the token for every
download and never prints it):

```bash
export GOOGLE_ACCESS_TOKEN=$(poetry run poe gdrive-token)
```

The token lasts an hour; run `poe gdrive-token` again for a new one. The sign-in saved by `poe gdrive-login` is used by
`poe publications pull` and `poe data pull`, but not by the script, which reads only `GOOGLE_ACCESS_TOKEN`.

## Inputs and setup

The repository expects the complete audit CSVs and supporting data in `../data/<city>/`. Split copies of the oversized files are not used. The analysis also uses the ICE 287(g) roster and the prepared misuse workflow input described in `MISUSE_ARTICLE_REVIEW.md`. Facts that belong to one city (what its records response contained, the policy documents it links, quirks of its files) are written in that city's notebook, in the cells tagged `per-city`, not here.

### Preparing a city's input files

The procedure is the same for every city:

1. Keep the files exactly as received in `../unredacted-data/<city>/`. Nothing there is published or analyzed.
2. If the department returned its Flock exports as PDFs instead of CSVs, rebuild the CSVs first. `pdflock` reads each table from the PDF's text layer (columns from the header, rows from line positions, tables split across pages included), tells the four export kinds apart by the PDF's title, checks the result and reports the fields the print clipped, which are not in the PDF. Install its dependency once with `poetry install --with pdf`, then run `poetry run poe pdflock <locality> <pdf folder> <output folder>` with the output folder inside `../unredacted-data/<city>/` (existing files are never overwritten). Each CSV gets a sidecar naming its source PDFs and their hashes. `<locality>` is a name in `flock.pdflock.LOCALITIES`; a department whose PDFs differ from the standard layout gets a small subclass of `FlockPdf` there, as `flock/pdflock/saginaw_twp.py` does for one department.
3. Redact into a fresh folder with the city's redaction script (`scripts/redact_<city>_inputs.py`; `scripts/redact_novi_inputs.py` is the one to copy). It redacts the audit CSVs and copies the reviewed-safe files with their relative paths, and refuses to overwrite an existing output. See [Redaction](#data-preparation-local-redaction) below.
4. Put the reviewed result in `../data/<city>/`. The notebook reads `../data` unless a run passes another `INPUT_DIR`, so a tree kept elsewhere is used by passing that folder (see [Run the report](#run-the-report)).
5. Name the audit exports as Flock does, with the dates they cover (for example `Network Audit Log8_1_2026-8_31_2026-<Agency>-Network-Audit.csv`). The notebook finds each file by its role with `flock.sources.discover`, so no file list is edited. A study window that matches no file, or two, stops the run and names the candidates; combine several exports for one window into one CSV first.
A report that sets `input_sources` in `config/reports.toml` (the Novi reports do) needs a row in that table, under the data folder, for every file it reads: `source_file`, `capture_basis` (how you know where it came from) and `sha256`; the library's `provenance/input_sources.py` describes the other columns. A run stops at the end if a file has no row or has changed, so after replacing or editing an input, update its `sha256` (`shasum -a 256 FILE`). Each data folder has its own table, and `notes` is published in `manifest.json`.

6. Put records from a response that the notebook does not read as data (the request, the agency's reply, production letters) in `../data/<city>/foia-other/`. The notebook records every file there as an input, so it is hashed in the run manifest and listed in `source_manifest.tsv`. A file that arrived with the response and is read as data stays beside the other data files and is recorded as a dataset.

Reviewed agency geography is maintained in `../data/supplemental_agency_data.csv`, keyed by exact department name. It records county, state, and optional statewide jurisdiction, for the agencies of every county a report covers (the notebook names its home county). An agency whose jurisdiction crosses a county line lists each county, separated by `;` (`Genesee; Livingston; Oakland`), and counts as in the home county if any of them is. The report assumes every home-county agency label in the data is listed there; any other Michigan label, listed or not, is treated as outside the home county. State is inferred from unlisted department labels.

Install Poetry 2.x once as a separate command-line tool (for example, with pipx). Use Python 3.14 for the tested environment; Python 3.11–3.14 are supported. Poetry reads dependencies from `pyproject.toml` and the committed `poetry.lock`. From `code/`, install the locked environment first; Poe then provides the project tasks:

```bash
poetry sync
poetry run poe setup
poetry run poe verify
poetry run poe versions
```

`poetry run poe setup` refreshes the locked dependencies into Poetry's environment for this checkout and registers the `flockdata` Jupyter kernel in that environment. The tracked source is `<city>_flock_data_analysis.py`, a Python file with notebook cell markers. The `.ipynb` is a local working copy and is ignored by Git. `poetry run poe notebook` creates it from the tracked source if it is missing; `poetry run poe sync` synchronizes changes between the paired files. Both act on every report's notebook; `--report <report id>`, one of the ids in `config/reports.toml`, limits them to one.

The `flockdata` kernel is installed inside that environment; setup refreshes it for the current checkout. Pandoc is a separate system dependency required to create DOCX files and is reported by `poetry run poe versions`.

### Using VS Code

Each checkout or worktree needs its own setup. Open its folder in VS Code, then in the integrated terminal run:

```bash
poetry sync
poetry run poe setup
poetry run poe vscode
```

1. Install the Python, Jupyter, Jupytext Sync, Ruff and Mypy Type Checker extensions (`poe vscode` prints their ids).
2. From the Command Palette, run **Python: Select Interpreter** and choose the interpreter whose path `poe vscode` printed, then run **Developer: Reload Window**.
3. If the `.ipynb` files do not exist yet, create them with `poetry run poe materialize` (existing copies are kept).
4. Open the `.ipynb` and choose the same interpreter as its kernel.

Jupytext Sync keeps the `.py` and `.ipynb` paired files in step when you save either one. Without it, VS Code does not synchronize them: save the notebook, then run `poetry run poe sync`.

`poe vscode` writes `.vscode/settings.json`, which Git ignores, and keeps any other settings already in it. It turns off Pylance's error reporting, so the Problems panel shows what Ruff and Mypy report under this project's configuration. Ruff skips notebooks; `poetry run poe check-static` runs the checks the commit hook runs.

When changing a Python helper under `flock/`, restart the notebook kernel before rerunning the notebook. Re-executing the import cell alone does not reload modules already imported by that kernel.

Other Poe tasks are `poetry run poe test` for pytest, `poetry run poe integration` for the opt-in full-notebook Papermill test, `poetry run poe ij prepare|import|export --data-dir DIR` for the IJ review workflow, `poetry run poe prepare-article-review` and `poetry run poe import-article-review` to review any other article batch (all four take `--agencies` and `--review-dir`; the batch commands also require `--input`), `poetry run poe notebook` to open JupyterLab, `poetry run poe execute` to run the report and replace the standard outputs, `poetry run poe execute --output-root DIR` for a one-off run elsewhere, and `poetry run poe verify` to check the editable package and kernel. Use `poetry run poe snapshot <command>` for snapshot operations; `poetry run notebook-baseline <command>` remains an installed command-line entry point for the same CLI.

Notebook execution uses a local loopback socket and loads the large CSVs into memory. Each output run records package versions and hashes of the source files/code used.

## Classify agencies by county

A report that says how many searches came from outside its home county needs each Michigan agency label assigned to a county. The decisions live in `../data/supplemental_agency_data.csv` (columns `department_name`, `county`, `state`, `jurisdiction`), one file shared by every report; a report names its own home county. An agent takes a first pass in a spreadsheet, and a person decides each row. This follows the IJ article review (`MISUSE_ARTICLE_REVIEW.md`): the agent's recommendation and the human's decision are kept in separate fields, and only a human decision changes the agency file.

### Objective and outputs

Add the home county's agencies, and the statewide agencies, to the agency file. An agency whose jurisdiction crosses a county line lists each county, separated by `;` (`Genesee; Livingston; Oakland`), and counts as in the home county if any of them is. A Michigan label that is not listed there counts as outside the home county, so a missed home-county agency understates the county's share. For each batch keep: the worksheet (`../data/agency_county_review.csv`), the agent's searches and sources in its rows, and the updated agency file.

### Inputs

- A report's `outside_agencies.tsv` (its exported agency counts, with `state_code`).
- The agency file, for decisions already made.
- This procedure, given in full to each agent. Agents do not share conversation context.

### Prepare the worksheet

```bash
poetry run poe agency-county prepare ../exports/REPORT ../data/agency_county_review.csv
```

This adds one `pending` row for every label whose state is Michigan or unresolved (an unresolved label can still be a Michigan agency), ordered by search count. Run it again for another report: existing rows and decisions are kept, and only new labels are added.

### What to decide for each label

County, state, and whether the agency is statewide. The county is the county of the agency's headquarters, written without "County" (`Genesee`). A statewide agency, such as the State Police, has no county and `jurisdiction` `statewide`. A label with no Michigan agency behind it, such as an out-of-state or federal agency, is left unlisted.

### Sources and identity

Check, in order: the agency's own website, the county's website, then the state or county directory of law enforcement agencies. Match on the exact label and the state; the same agency name occurs in several counties and states. Do not infer a county from a name alone.

### Ambiguous cases

The agent proposes nothing and leaves `proposed_county` blank for these; a person decides them. Describe the ambiguity in `review_scope_note`.

- An agency whose jurisdiction spans counties, or a regional authority or consortium.
- Tribal, campus, airport and task-force agencies.
- A deactivated agency, or a label that names a place in more than one county.
- A label whose evidence conflicts.

### Agent procedure

Use a fresh agent for each batch of about 40 labels. For each label the agent searches the public web using only the agency's name and state. Searches never include anything about the requester, the project or the records the labels came from. The agent saves its result for the batch before starting the next, and records only what a source supports; it does not guess to fill a row.

Agent fields, filled for each label:

- `proposed_county`, `proposed_state`, `proposed_jurisdiction`: the proposal.
- `review_confidence`: the agent's score from 0 to 1. It is a triage signal, not a probability.
- `review_basis`: `agency website`, `directory`, `label only` (county read from the label itself) or `unresolved`.
- `review_evidence`: a short reason with the source URL.
- `review_scope_note`: any ambiguity or limitation.
- `agent_model`: the model that made the proposal.

### Human review

Open the worksheet in a spreadsheet. A row's decision is `human_decision`:

- `accepted`: use the agent's proposal as it stands.
- `corrected`: use `human_county`, `human_state` and `human_jurisdiction` instead.
- `unresolved`: leave the label unlisted for now.
- `pending`: not yet reviewed.

Record your name in `human_reviewer` and any reasoning in `human_notes`. Review every row below 0.9 confidence, every `label only` or `unresolved` basis, and every ambiguous row. Spot-check about one in ten of the rest. Also scan the whole list for labels that name the home county or its cities, because a missed one is the costly error.

### Apply the decisions

```bash
poetry run poe agency-county apply ../data/agency_county_review.csv --exports-dir ../exports/REPORT
poetry run poe agency-county apply ../data/agency_county_review.csv --exports-dir ../exports/REPORT --write
```

The first command shows what would change. Only `accepted` and `corrected` rows with a reviewer name are applied. The command refuses a label that is not in the report's data, a county written with "County", a state that is not two letters, and a statewide agency with a county.

### Completion

Before calling a batch complete:

1. Every assigned label has a row, and no `pending` rows remain for the batch.
2. The agency file's changes were shown and then written.
3. The agency file still has one row per label.
4. Every report that uses the file was re-run, and a county's counts changed only where expected. The counts of agencies that were already classified are the check that classification stayed the same.
5. The decisions are recorded for the report's methods guide, which says the list was reviewed manually.

## Data preparation: local redaction

The redaction tools can prepare a separate, redacted copy of structured audit
data. They never overwrite source files. The detector uses
[Microsoft Presidio](https://github.com/data-privacy-stack/presidio) and
[spaCy](https://spacy.io/). These are an optional Poetry dependency group
because they add a substantial NLP dependency stack that is only needed for
this workflow; the regular report and test workflows do not need it. Install
the group and its English model once:

```bash
poetry install --with redaction
poetry run python -m spacy download en_core_web_sm
```

The policy is designed for Flock audit CSV fields and may need adaptation for
other data schemas. Before generating a copy, validate it against the input
files. For example (use the paths of the city's own files):

```bash
poetry run python scripts/validate_audit_samples.py \
  --input "../data/<city>/<organization audit export>.csv" \
  --input "../data/<city>/<network audit export, first window>.csv" \
  --input "../data/<city>/<network audit export, second window>.csv"
poetry run python scripts/validate_redaction.py \
  --input ../data/<city>/event-logs.csv
```

The sample validator checks plate masking and preservation of selected
structured fields. The event validator checks explicit plate and email
patterns, DOB-cued dates, and sampled controls. Both report counts and avoid
printing source text.

For a human review of proposed removals and unflagged controls, build a local
HTML page. Supply the event CSV and one or more audit CSVs to sample. By
default, the generated page is written under `../tmp/`, outside the source data
directory and Git repository; `--output` can select another location.

```bash
poetry run python scripts/build_redaction_review.py \
  --event-file ../data/<city>/event-logs.csv \
  --audit-file "../data/<city>/<organization audit export>.csv" \
  --audit-file "../data/<city>/<network audit export, first window>.csv" \
  --audit-file "../data/<city>/<network audit export, second window>.csv"
```

Open `../tmp/redaction-review.html`. The page contains excerpts from source
records, so keep it local and private. For flagged examples, **OK** means
redact and **Oops** means keep. For unflagged controls, **OK** means no target
PII was missed and **Oops** means review the detector. Decisions and notes
autosave in that browser; **Export decisions JSON** saves statuses and
identifiers, not the source excerpts. There is no importer for that JSON: use
the review to refine the redaction policy, then rerun the validators.

Build a city's redacted input tree with its script (Novi's is the example to copy):

```bash
poetry run python scripts/redact_<city>_inputs.py
```

The script redacts audit CSVs, copies the reviewed-safe FOIA and support files,
preserves their relative paths, and prints aggregate counts. The default output
root is `../tmp/redacted-data`; use `--output-root` to choose a fresh location.
It refuses to overwrite existing outputs. A full run can take hours. For one
CSV, use `scripts/redact_inputs.py` with explicit `--input` and `--output`
paths. Validate the generated event file with
`scripts/validate_redaction.py --input ../tmp/redacted-data/<city>/event-logs.csv`.
The notebook reads from `../data/` by default; to analyze the generated tree,
pass `../tmp/redacted-data` as Papermill's `INPUT_DIR` parameter as shown in
[Run the report](#run-the-report). Treat generated output as a prototype until
you have reviewed and accepted it.

### Replacing people's names with IDs

Some departments' exports name the officers who searched, in the `Name` and `User` columns and in event details, hotlist names and audience lists, and a department's own masking can miss some of these fields. `scripts/redact_data_tree.py` can replace them itself: with `--pseudonymize-people --pseudonym-salt-file FILE` every such name becomes `Officer-<10 hex digits>`, the same ID for the same person in every file of the run, and `Case #` is masked. It is off by default, and the two options must be given together.

The salt is a secret of at least 16 characters. Keep it with the city's other unredacted files, in `../unredacted-data/<city>/pseudonym-salt.txt`, readable only by you (`chmod 600`), and use one salt per city so that a person is not given the same ID in two cities' data. The same salt gives the same IDs on every run, so keep a second copy somewhere safe, such as a password manager: if it is lost, the IDs cannot be reproduced and anything built on them has to be redone. Anyone who has it can check a guessed name against an ID, so it is never published, committed or printed, and it is never put in the redacted data.

## Working from a Git worktree

A worktree has its own code, but the data, exports and snapshots are the main
checkout's: relative paths such as `../data` and `../exports` (including `--input-root`
and `--output-root`) are measured from the main checkout's code folder, which is read
from the worktree's `.git` file, so nothing needs setting (and Git is not run). If the
main checkout cannot be found (a damaged worktree) the commands stop and say so.
`NOTEBOOK_PROJECT_ROOT` still overrides it, for a checkout kept somewhere that cannot
be found. Setting it to the worktree's own folder turns the detection off:

```bash
poetry run poe snapshot capture                   # in a worktree: the main checkout's data
export NOTEBOOK_PROJECT_ROOT=/path/to/FlockData/code   # only to override it
```

Code and `config/` stay in the worktree; `.snapshots/` is the main checkout's, so
the worktree compares against its accepted snapshot. A checkout that is not a
worktree is its own project root.

Remove a worktree with `poetry run poe worktree-remove NAME` from the main checkout
(NAME is a folder under `.claude/worktrees`, or give a path), not with a bare
`git worktree remove`: Poetry keeps one virtualenv per worktree folder in
`~/Library/Caches/pypoetry/virtualenvs`, and Git leaves it behind. The command removes
that worktree's environments with `poetry env remove --all`, then runs
`git worktree remove`. A `.venv` that is a symlink is unlinked first, leaving
the environment it points to. It refuses the main checkout, a folder that is not a linked
worktree of this repository, uncommitted changes (`--force` removes them anyway), a
locked worktree, a worktree folder that no longer exists, a worktree with no
`pyproject.toml` of its own (Poetry would then act on the main checkout's environment, so
remove that one by hand), and a detached HEAD whose commit is on no local or remote branch (`--force`
removes it anyway; a detached HEAD already on such a branch needs no `--force`). Unlock a
locked worktree first with `git worktree unlock PATH`; the command never unlocks it. Files
Git ignores in the worktree (such as `.venv`, caches and local config) are deleted with it.
Run it from outside the worktree. NAME may end in a slash; a relative path is resolved from the
repository root (the directory `poe` runs in). It keeps the branch; add `--delete-branch` after the PR
is merged to run `git branch -d` on it (Git refuses if the branch is unmerged, and it is then kept).

A worktree whose folder was deleted some other way leaves an orphan environment. List
`~/Library/Caches/pypoetry/virtualenvs` (names look like `flock-data-<hash>-py3.14`) and
delete by hand the ones no worktree uses. If Git still lists the deleted folder, the command
says so and starts nothing: run `git worktree prune`, then delete the orphan environment.
(`git worktree prune` skips locked entries, so a locked one is refused as locked first: unlock it, then run the command again.)

## Project layout

```text
FlockData/
├── data/<city>/                      # Audit exports, FOIA source records, and Directive 581 PDF
│   └── foia-other/                 # FOIA request, response, and production records that are not read as data
├── data/derived/                   # Generated notebook input data
├── exports/<city>-analysis/          # Generated Markdown/Word reports and supporting data
└── code/
    ├── <city>_flock_data_analysis.py  # Tracked notebook source
    ├── <city>_flock_data_analysis.ipynb # Local working copy, generated as needed
    ├── scripts/ij.py              # IJ review workflow: prepare, import, export
    ├── scripts/misuse_workflow.py  # Review CLI for any other article batch
    ├── flock/                      # Analysis, quality, story helpers, exports
    ├── tests/
    └── EXPORTS.md                  # Export row grains and interpretation
```

`<city>_flock_data_analysis.py` is the reviewed, editable source for the narrative and analysis flow, including the Council presentation title, slide order, copy, notes, metrics, figure selection, and blog URL/QR settings. The QR code is regenerated from the configured URL for each notebook run. Standard slides use a visible, clickable URL and QR in the footer; the opening and closing slides use larger body callouts. Reusable PowerPoint composition lives in `flock/presentation.py`; slide figures are read from the unnumbered images generated in the same notebook run. The ignored `.ipynb` is generated from it when needed.

The Markdown files in `../data/<city>/foia-other/` are the source of truth for FOIA details. The notebook appendix reads those records directly; contact-email metadata is omitted from the rendered report.

The article-by-article process and review decisions are documented in [MISUSE_ARTICLE_REVIEW.md](MISUSE_ARTICLE_REVIEW.md). Agent confidence is a review score, not a calibrated probability; the current provisional acceptance threshold is 0.90. The separate IJ review commands below prepare and apply the reviewed contents the report reads.

The notebook reads the IJ export and two files written from the review decisions,
`../data/<city>/ij/ij_flock_matches.csv` and `../data/<city>/ij/ij_corrections.csv`, with
`poetry run poe ij export --data-dir ../data/<city>`; MISUSE_ARTICLE_REVIEW.md has the column
definitions. Review decisions live in the file every project shares, `../data/ij/ij_review.csv`.

## Review IJ articles and record corrections

The IJ review commands take one argument, `--data-dir DIR`: the project's data
directory. All IJ files live in its `ij/` subdirectory, including the agency list
`ij/agencies.txt` (one Flock organization name per line, no header). Only agencies
on the list can be accepted. MISUSE_ARTICLE_REVIEW.md lists every file.

From `code/`, prepare the review queue and generate its local page:

```bash
poetry run poe ij prepare --data-dir ../data/<city>
```

Open `ij/review/ij_review.html` in the data directory in a
browser. The page reviews articles by URL, with one association row per
candidate agency. Its **Article corrections** section records optional title
and URL replacements, plus incident type, report date/period, and description
corrections keyed by incident ID. Use correction notes to record the reason or
supporting source. The original IJ values remain visible in the form.

Agency edits and corrections autosave in that browser's Local Storage. Use
**Export changed rows CSV** for a portable copy; the single file contains
`association`, `article_correction`, `incident_correction`, and
`supplementary_source` rows, each stamped with the reviewer name typed at the top
of the page and the time. **Import
review CSV** restores an exported file into the page. Keep the CSV as the
durable handoff; browser storage is specific to the browser and page path. The IJ batch downloads as `ij_review-changes.csv`.
Article sites may block the embedded preview; use **Open article in new tab**.

Import the downloaded CSV to validate and persist the changes, then refresh the
review page:

```bash
poetry run poe ij import --data-dir ../data/<city> "$HOME/Downloads/ij_review-changes.csv"
```

Import validates the whole CSV before writing, merges it into the durable
`../data/ij/ij_review.csv` (shared by all projects; an unmatched decision is recorded for this project only), and backs up the previous file under
`code/tmp/article-review-backups/`. Then write the files the notebook reads:

```bash
poetry run poe ij export --data-dir ../data/<city>
```

The notebook is not rerun automatically; run it after exporting to use the updated
agency associations and article corrections.

### Review an alternate article batch

An agent can provide a tab-separated file with one row per article URL in the
same format as the review queue (`ij/ij_review_queue.tsv`). Prepare a separate page by passing
that file; IJ data is not refreshed for this command:

```bash
poetry run poe prepare-article-review --agencies path/to/agencies.txt --review-dir path/to/review \
  --input "$HOME/path/to/non_ij_misuse_article_review.tsv"
```

The page and review queue are written under the review directory using the
input basename. The browser
downloads `<basename>-changes.csv`. If two inputs share a basename, pass
`--review-name ...` to both commands to give the batch a unique name. Drafts are
isolated by generated page path, and imported results are kept in a separate
`<review-dir>/<basename>-overrides.csv` store for each batch.

Import against the same input file. This validates all URLs and incident IDs
against that batch and rebuilds its page:

```bash
poetry run poe import-article-review --agencies path/to/agencies.txt --review-dir path/to/review \
  --input "$HOME/path/to/non_ij_misuse_article_review.tsv" \
  "$HOME/Downloads/non_ij_misuse_article_review-changes.csv"
```

For non-IJ batches only, add `--merge-input` to also write association-level
human decisions into an importer-managed `human_review_json` column in the input
TSV. The command validates first, saves a timestamped backup, then atomically
replaces the input and regenerates the page. IJ input is never changed, and
`--merge-input` is refused for it. This review phase records decisions and
corrections; it does not add articles or incidents to the notebook.

The prior Google Doc used for numeric comparison is available at: https://docs.google.com/document/d/1yndDCXsbwjGoai9rYCRNW-Eo-nEMuo8hhHnzxsOyH6U/edit

## Validation

Run `poetry run poe test` and execute the notebook after updating its source or analytical helpers. See [VALIDATION.md](VALIDATION.md) for the latest completed checks. See [EXPORTS.md](EXPORTS.md) for the intended report outputs and the purpose of supporting files.

## Shared library

The report registry format and the record of what produced a run (the manifest and its seal, the input records, the
Git state and the lockfile check) come from
[CivicNotebookTools](https://github.com/SuspectClass/CivicNotebookTools). `pyproject.toml` names its `main` branch, and
`poetry.lock` records the exact commit, so installs repeat and the library moves only when you ask. To take newer library
code:

```bash
poetry update --lock civic-notebook-tools
poetry install --with storage,redaction   # not `sync`, which removes packages outside these groups
```

`poetry lock` alone keeps the locked commit. Then run `poetry run poe check`, compare a snapshot from before with one
from after, and commit `pyproject.toml` and `poetry.lock`.

To try library changes you have not committed, run `poetry run pip install -e ../CivicNotebookTools` with a path to
your checkout; runs then refuse to seal, because the lockfile cannot say which library code ran, until `poetry sync`
restores the locked one.

## Shared snapshot and baseline review

The `snapshot` command is CivicNotebookTools' (`civic_notebook_tools.snapshot`), with project settings in
`config/reports.toml`, the command in `flock/commands.py` and FlockData's adapter (input paths, how each report
names its files, output handling) in `flock/snapshot_adapter.py`. Change the shared behavior in the library,
and FlockData's in the adapter.

All reports run from the shared CLI. Each city has two, `<city>-analysis` and
`<city>-just-the-facts`, which share the city's notebook. To capture a first baseline:

```bash
poetry run poe snapshot capture .snapshots/pre-refactor-YYYY-MM-DD
```

Repeat against the accepted capture, generating an HTML review and JSON comparison:

```bash
poetry run poe snapshot repeat --open
```

Other common commands:

```bash
poetry run poe snapshot verify
poetry run poe snapshot compare --open
poetry run poe snapshot accept
poetry run poe snapshot cleanup                 # Preview only
poetry run poe snapshot cleanup --apply --keep-newest 5
```

Automatic cleanup runs after successful captures and repeats. It keeps the newest
five captures plus `latest`, `accepted`, and any paths named for that operation.
Use `--no-cleanup` to preserve every capture for one run, or `--cleanup
--keep-newest N` to override the retention count. The cleanup command itself previews
by default and deletes only with `--apply`.

Snapshots are captures under `.snapshots/` (the `directory` setting in the `[snapshot]` table of
`config/reports.toml` moves them, as a path relative to the checkout that may start with `..`; the untracked `config/reports.local.toml` can override any of them key by key except `png` and `tsv`, which define what "equal" means for every checkout, so one worktree can keep its own snapshots and its own `accepted`; `timeout` sets the
seconds a cell may run, 60 if it is not set, and `--timeout` overrides it); `latest` moves after a successful
capture and `accepted` moves only when explicitly accepted. New captures save the
report config, lockfile and kernel spec, record the starting Git state and input
hashes, retain executed notebooks, and validate required exports. Code and inputs
are read from the working tree during execution; provenance describes the state at
capture start and does not prove that files stayed unchanged while the notebooks
ran. New captures do not bundle source or input bytes. Verification reports whether
recorded inputs still match files on disk. Captures in the earlier `copied-runner-2`
layout remain verifiable; the older `copied-runner-1` format is unsupported.

Keep captures local; they contain private report outputs and executed notebooks.
Old `.notebook-baselines/` captures are not migrated into the snapshot format.

Each snapshot execution uses an offline kernel spec stored in the capture and runs
the notebook from the project directory, with generated notebooks and exports in
scratch space. The HTML review is self-contained and compares report
text, analytical exports, report-linked figures, and Office package contents. PNGs
compare by pixels; TSV row order is ignored. For `source_manifest.tsv`, byte counts
and input hashes are excluded from table equality while the original input hashes
remain in provenance.
The standalone duplicate PNG copies are omitted when the report already links to
the figure. Provenance changes appear separately from output changes. A differing
output exits with status 1; execution or evidence errors exit with status 2.

The full Papermill integration check is opt-in because it executes both complete analyses:

```bash
poetry run poe integration
```

The repository does not publish or send the draft externally. The owner should review and edit the commentary before sharing the report.

## Pyflakes checks

Run `poetry run poe lint` (or `poetry run python scripts/lint.py`) to check tracked Python
sources, including the notebook source, with Ruff's Pyflakes (F) rules. Local untracked research
scripts are left outside this check. Generated notebooks, baseline captures and
`tmp/` are excluded. Check new Python files explicitly with
`poetry run ruff check path/to/file.py` before staging them.

## Type checks

Run `poetry run poe typecheck` (or `poetry run mypy`) to check `flock/`, the tracked
notebook source, and the export, lint, setup-verification, and task-helper entry points.
MyPy targets Python 3.11, the declared minimum, and checks untyped function
bodies. This is incremental typing: missing third-party stubs are allowed and
unannotated interfaces still limit what it can prove. Tests and the remaining
workflow/research scripts are outside the initial check scope. A passing check
does not establish runtime support across all declared Python versions.

Papermill's `INPUT_DIR` and `OUTPUT_DIR` remain literal string parameters (supplied by the run);
`INPUT_ROOT` and `OUTPUT_ROOT` are their derived Path values used by the report.

## Task groups and command arguments

Run `poetry run poe` to list tasks. `poetry run poe check-static` runs Ruff and
MyPy; `poetry run poe check` adds unit tests without private notebook execution.
`poetry run poe check-full` also runs the local two-report baseline comparison and
requires the private inputs and an accepted baseline. Synthetic smoke coverage
is planned separately; it is not included in `check` yet.

Poe forwards arguments directly: use `poetry run poe snapshot --help`
or `poetry run poe prepare-article-review --agencies /path/to/agencies.txt --review-dir /path/to/review --input /path/to/articles.tsv --review-name batch`.
The old Makefile has been removed. Replace FILE/INPUT/REVIEW_NAME/MERGE_INPUT
assignments with a positional CSV path, `--input`, `--review-name`, and
`--merge-input`, respectively; snapshot options no longer need an ARGS wrapper.

`poetry run poe research-batch` and `poetry run poe research-status` preserve the
local research entry points. These require the separately maintained local
research scripts, which are not currently tracked in this repository. Batch
options use `--batch`, `--size`, `--delay`, and `--limit`.

## Git hooks (opt-in per clone)

After installing the locked environment, enable both hooks explicitly:

```bash
poetry run poe enable-hooks
```

The versioned `.pre-commit-config.yaml` runs `poetry run poe check-static`
(Ruff and MyPy) before commits and `poetry run poe check` (static checks plus
unit tests) before pushes. These check the configured project scope rather than
only the filenames in a commit. Failures block the commit or push. Hooks use the
project's installed Poetry environment and do not fetch separate hook repositories.

Installation is local to each clone and is not part of setup. Private notebook
execution and baseline comparison remain explicit tasks; neither hook runs them.
The push check will include synthetic smoke coverage when that task is added.
Run the hook checks manually with:

```bash
poetry run pre-commit run --all-files --hook-stage pre-commit
poetry run pre-commit run --all-files --hook-stage pre-push
```

## Report and export requirements

A report notebook declares its own contract, and `flock/report_contract.py` only checks the notebook against it.
Nothing about one report is listed in the library. The notebook has:

- a cell tagged `report-declaration` of literal assignments: `REPORT_STEM` (the name of its `.md`, `.docx` and image
  folder), `EXTRA_REPORT_FILES` (files it writes besides those and `SCHEMAS.md`, such as a presentation), and
  `REQUIRED_OUTPUTS` / `OPTIONAL_OUTPUTS` (named `report_markdown` outputs that no template cell stands behind);
- Markdown cells tagged `markdown-template:<name>`, each name unique. A template cell is a required output unless it
  also carries `optional`; one also tagged `commentary` is left out of the data-only report; one also tagged
  `report_internal` is notebook-only prose (the blog post);
- a `parameters` cell with at least the names a run supplies (`INCLUDE_COMMENTARY`, `REPRODUCE_PUBLICATION`,
  `INPUT_DIR`, `OUTPUT_DIR`, `TEMPLATE_NOTEBOOK_PATH`), plus any of its own.

Figures and tables are not listed anywhere: each is written where the notebook renders it. `config/reports.toml` only
says which notebook is which report and where its data, exports and publications go.

Dynamic report narrative uses `report_markdown(text, name)`. Report tables use
`ReportDisplay.display_table(..., name=...)` or an explicitly named bounded
`preview_table`. An unnamed preview stays notebook-only and does not increment
the report table counter. Figures use `figman.render(fig, semantic_name)`;
duplicate names, unsafe names and missing alt descriptions fail. These helpers
persist `flock_report_v1` output metadata so export can select the intended
Markdown, HTML table, or PNG representation without a live kernel.

Export ignores unmarked code outputs, logs, implicit DataFrame results, and all
`report_internal` cells. Static Markdown remains report content unless tagged
internal or as a template. Required templates and rendered outputs must be
present exactly once. Commentary-off intentionally omits the declared commentary
sections and leaves the deferred executive summary empty. Missing/duplicate
identities, unsupported output representations, and missing/empty required files
fail export. Save and rerun older notebooks before exporting: outputs created
before this contract have no report identities and are refused.

Reports keep relative semantic media paths. Descriptive alt text is written in the
notebook, in the `figman.render(fig, name, alt_text=...)` call beside each plot, and is
included in Markdown and Word accessibility descriptions without adding visible captions.
This deliberately changes the nine Markdown image descriptions relative to the
pre-contract baseline; figure titles, numbering, pixels and report wording stay
the same. Review the candidate before separately accepting it.

Re-export to the original run's `exports/` directory (or copy its complete
artifact bundle first). Export validates supporting tables and run files too;
a fresh destination containing only Markdown and DOCX is an incomplete report.
This inventory checks file presence/content boundaries, not analytical validity.
