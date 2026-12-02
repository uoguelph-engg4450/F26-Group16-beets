# beets: ENGG 4450 Group 16 (Fall 2026)

This repository is our team's copy of [beets](https://github.com/beetbox/beets)
2.14.1, the open-source music library manager. Over four sprints we studied its
architecture, fixed two real bugs and added a requested feature: **selective tag
writing** (upstream issue [#3720](https://github.com/beetbox/beets/issues/3720)).

This file explains how to install, run and test our final version. The original
beets README is still in [`README.rst`](README.rst).

| | |
|---|---|
| **Final version** | Tag **`a4-final`** (commit `b3e22ae`). It contains the work of every sprint |
| **Final test suite** | Phase 4: `test/ui/commands/test_write.py`, `test/ui/commands/test_write_fields.py`, `test/test_write_protection.py`, `test/test_library.py`. Phase 2: `test/plugins/test_lyrics.py`, `test/plugins/test_embedart.py`, `engg4450/assignment2/acceptance/` |
| **Jira** | https://4450-group16.atlassian.net/jira/software/projects/KAN/boards/2 (project `KAN`) |
| **Team** | Zaryan Syed (Scrum Master), Abdul Moeiz Ahmed (Product Owner), Abdul Hadi, Faraz Afnan Haque, Hasan Shariq, Shailen Naik |

---

## 1. What we changed

| Sprint | Work | Where it is in the code |
|---|---|---|
| 1: Reverse engineering | UML models (39 diagrams covering 585 classes) and an architecture review of beets. No code changes | Phase 1 report |
| 2: Bug fixes | **#7070**: synced lyrics ending with a blank line were wrongly rejected. **#5937**: the embedart `quality` setting was ignored when art was embedded during import | `beetsplug/lyrics.py`, `beetsplug/embedart.py`; tests in `test/plugins/`; acceptance tests in `engg4450/assignment2/acceptance/` |
| 3: Requirements analysis | Requirements, use cases and design for #3720. No code changes | Phase 3 report |
| 4: New feature (#3720) | `beet write -F/--field`, `beet write -e/--exclude-field` and the `write.exclude_fields` config option | `beets/ui/commands/write.py`, `beets/library/models.py`, `beets/config_default.yaml`, `docs/reference/cli.rst`, `docs/reference/config.rst` |

### The new feature in one minute

Before our change, `beet write` copied **every** changed tag from the beets
library into your music files. Now you can choose which ones:

```bash
beet write -F title              # write only the title
beet write -F title -F artist    # write only these two fields
beet write -e genres             # write everything except genres
beet write -p -F title           # preview (-p) what would be written; change nothing
```

You can also protect fields permanently in your config file. After that, a plain
`beet write` never overwrites them:

```yaml
write:
  exclude_fields: [genres, comments]
```

Rules:

- `-F` and `-e` take **one field per flag**. Repeat the flag to give more fields.
- Naming a protected field with `-F` writes it for that one run.
- `-e` always wins over `-F`.
- An unknown field name on the command line is an **error**, and nothing is written.
- An unknown field name in the config file only gives a **warning**.

---

## 2. Requirements

- **Python 3.10 to 3.14** (we tested with 3.12). Check your version with `python --version`.
- **Git**.
- Windows, macOS or Linux. The tests and the demo need no accounts, API keys or
  internet services.

---

## 3. Install

```bash
git clone https://github.com/uoguelph-engg4450/F26-Group16-beets.git
cd F26-Group16-beets
git checkout a4-final
```

Create and activate a virtual environment:

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

Install beets from this folder, together with the plugin extras and the test tools:

```bash
pip install -e ".[lyrics,fetchart,embedart]" pytest pytest-cov requests-mock pillow
```

Check that the install worked:

```bash
beet version        # beets version 2.14.1
beet write --help   # lists -F/--field and -e/--exclude-field
```

> **Why the extras?** The Phase 2 lyrics and embedart tests need
> `beautifulsoup4`, `langdetect`, `requests` and `pillow`. Without them, the tests
> fail with `No module named 'bs4'` or `No module named 'PIL'`.

> **Windows tip:** if PowerShell refuses to run `Activate.ps1`, first run
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`. This changes the
> setting for that window only.

---

## 4. Run the application (safe demo)

These steps use a sample MP3 that comes with the beets tests and a separate demo
config, so **your own music and beets settings are never touched**. Run them from
the repository folder with the virtual environment active.

### 4.1 Set up a demo library

**Windows (PowerShell)**

```powershell
$demo = "$env:TEMP\beets-demo"
Remove-Item -Recurse -Force $demo -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$demo\music","$demo\cfg" | Out-Null
Copy-Item test\rsrc\full.mp3 "$demo\music\song.mp3"
@"
directory: $demo/lib
library: $demo/cfg/library.db
import:
  copy: no
  write: no
  autotag: no
ui:
  color: no
"@ | Set-Content -Encoding utf8 "$demo\cfg\config.yaml"
$env:BEETSDIR = "$demo\cfg"
beet import -A -q "$demo\music"
```

**macOS / Linux (bash)**

```bash
demo=/tmp/beets-demo
rm -rf "$demo"; mkdir -p "$demo/music" "$demo/cfg"
cp test/rsrc/full.mp3 "$demo/music/song.mp3"
cat > "$demo/cfg/config.yaml" <<EOF
directory: $demo/lib
library: $demo/cfg/library.db
import:
  copy: no
  write: no
  autotag: no
ui:
  color: no
EOF
export BEETSDIR="$demo/cfg"
beet import -A -q "$demo/music"
```

`BEETSDIR` tells beets to use the demo config and database instead of your own.
The first import may print several `Created database backup` lines. This is
normal.

### 4.2 Try the feature

```bash
beet ls -f '$artist | $title | $genres'
# the artist | full | the genre

# Change three fields in the library only (-W = do not write to the file yet)
beet modify -W -y "artist=New Artist" "title=New Title" genres=Jazz

beet write -p              # everything that would be written (the old behaviour)
beet write -p -F title     # only the title
beet write -p -e genres    # everything except genres
beet write -p -F titel     # typo -> "error: -F/--field: unknown field 'titel'"
```

The expected output of `beet write -p -F title` is:

```text
the artist - the album - full
  title: full -> New Title
```

### 4.3 Protect a field in the config

Add these lines to the end of the demo `config.yaml`:

```yaml
write:
  exclude_fields: [genres]
```

Then run:

```bash
beet write -p              # genres is no longer listed
beet write -p -F genres    # naming it with -F writes it for this run only
beet write                 # real write: artist and title are saved, genres is not
```

After the real write, the file holds `New Artist`, `New Title` and its original
genre, `the genre`. The library holds `Jazz`.

To start over, re-run step 4.1. When you are finished, close the terminal or clear
`BEETSDIR` (`Remove-Item Env:BEETSDIR` in PowerShell, `unset BEETSDIR` in bash),
so that beets goes back to your normal config.

For everyday use of beets, such as importing a real music collection, see the
official guide: https://beets.readthedocs.io/en/stable/guides/main.html

---

## 5. Run the tests

Run every command from the repository folder with the virtual environment active.

### 5.1 Phase 4: selective tag writing (#3720)

```bash
pytest test/ui/commands/test_write.py test/ui/commands/test_write_fields.py test/test_write_protection.py test/test_library.py
```

Expected: **254 passed, 2 skipped**, in about 10 seconds. The two skipped tests are
original beets tests.

To also measure coverage of the changed command:

```bash
pytest test/ui/commands/test_write.py test/ui/commands/test_write_fields.py test/test_write_protection.py test/test_library.py --cov=beets/ui/commands --cov-branch --cov-report=term-missing
```

The expected line is `beets/ui/commands/write.py  66  0  20  0  100%`, meaning 100%
statement and branch coverage.

> Pass a **path** to `--cov`, as shown. The module form
> (`--cov=beets.ui.commands.write`) can fail with a numpy
> "cannot load module more than once" import error.

### 5.2 Phase 2: bug fixes #7070 and #5937

Unit and regression tests:

```bash
pytest test/plugins/test_lyrics.py test/plugins/test_embedart.py
```

Expected: **154 passed, 20 skipped**. The skipped tests are original beets tests
that need network access.

Customer acceptance tests (CAT-1 to CAT-6). The script builds a throw-away library
for each test and does not need the internet:

```bash
python engg4450/assignment2/acceptance/run_acceptance.py
```

The expected last line is **`6 passed, 0 failed`**.

### 5.3 Full beets test suite (optional)

```bash
pytest test/
```

This takes a few minutes. On Windows, about 85 tests report errors and 1 fails,
because tools that beets can use are not installed (ImageMagick, GStreamer,
permission to create symlinks). The same tests fail on the unmodified beets code,
so our changes do not cause them. GitHub Actions ran the full suite on Ubuntu and
Windows with Python 3.10 to 3.14 for every pull request.

### 5.4 Code style and type checks (optional)

```bash
pip install ruff mypy
ruff check beets/ui/commands/write.py beets/library/models.py
ruff format --check beets/ui/commands/write.py beets/library/models.py
mypy beets/ui/commands/write.py
```

Expected: `All checks passed!`, `2 files already formatted` and
`Success: no issues found`.

---

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| `beet` is not recognised | The virtual environment is not active. Run the activate command from Section 3 again |
| `No module named 'bs4'` or `'PIL'` | Re-run the `pip install` line from Section 3, including the extras in quotes |
| beets asks "The database directory ... does not exist. Create it?" | `BEETSDIR` points to a folder that does not exist. Re-run step 4.1 |
| `error: -F/--field: unknown field 'title,artist'` | Use one field per flag: `-F title -F artist` |
| The `write.exclude_fields: unknown field` warning appears twice | A known cosmetic issue (defect D10 in our defect log). It does not affect the result |

---

## 7. Repository layout

```text
beets/                     beets source code
  ui/commands/write.py     the `beet write` command (Phase 4)
  library/models.py        Item.write() and the protected-field helpers (Phase 4)
  config_default.yaml      default for write.exclude_fields (Phase 4)
beetsplug/                 plugins (lyrics.py: #7070, embedart.py: #5937)
test/                      beets test suite, including our new tests
docs/                      beets documentation, updated for the new options
engg4450/assignment2/      Phase 2 sprint plan, use cases and acceptance tests
README.rst                 the original beets README
```

## 8. Branches and history

| Branch / tag | Contents |
|---|---|
| `a4-final` (tag) | **The final graded version**, integrating the Phase 2 and Phase 4 work |
| `main` | Final integrated version (`phase-4` merged in) |
| `phase-4` | Phase 4 integration branch. Every task was merged into it through a reviewed pull request (PRs #7 to #14) |
| `phase-2` | Phase 2 integration branch (PRs #1 to #5), released to `main` in PR #6 |

Every commit and pull request title starts with its Jira key (for example
`KAN-51`), so each piece of code can be traced back to its sprint task on the Jira
board.

## 9. Licence

beets is released under the MIT licence (see [`LICENSE`](LICENSE)). Our changes
are released under the same licence.
