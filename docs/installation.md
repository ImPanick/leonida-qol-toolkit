# Installation, update and uninstall

This release is a portable Python package. It installs no game files and includes
no native runner, loader, plugin binary or game detection. Python 3.11+ and the
standard library are enough to run the source. Git is needed for the release
guard tests and for exporting a new committed source archive.

## Run from source

Extract the public source archive and enter `leonida-qol-toolkit`:

```sh
python3 -m leonida_qol status
python3 -m leonida_qol demo
python3 -m unittest discover -v
```

The demo uses temporary synthetic data, prints its evidence and cleans up its
temporary database. No game needs to be installed or running.

## Optional local package installation

Use a dedicated virtual environment and your normal trusted Python tooling:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/leonida-qol status
```

Windows uses `.venv\Scripts\python.exe` and `.venv\Scripts\leonida-qol.exe`.
Source execution is the dependency-free option. Package builds require
setuptools 68+ and wheel; pip may fetch build tools unless they are already
available. For an offline build with those tools present, use:

```sh
.venv/bin/python -m pip install --no-index --no-build-isolation --no-deps .
```

The package has no runtime dependencies. No external install script is required.

## Data location and update

`presets`/`data` use the preset sidecar, `intents` uses its separate intent journal, and explicit configuration output creates a fresh settings file. Their default directory is
`$XDG_DATA_HOME/leonida-qol-toolkit`, or
`~/.local/share/leonida-qol-toolkit` when that variable is absent. On any platform,
prefer an explicit `--data-dir /path/to/toolkit-data` if desired. Choose a toolkit
folder separate from native saves. The owned databases are `toolkit.sqlite3` and optional `intents.sqlite3`;
SQLite may temporarily create its adjacent transaction journal.

Export a backup before replacing the source or installed version:

```sh
python3 -m leonida_qol --data-dir /path/to/toolkit-data presets export > presets-backup.json
```

Install a new source version using the same virtual environment, or replace the
old extracted source folder. Configuration files are explicit user files and
are never overwritten by an installer. Preset database/export and intent journal schema 1 are supported; flat configuration schemas 1/2 and editable workspace version 1 are supported. Unknown newer versions refuse to load. There is no automatic migration
or destructive repair. Restore an export into a fresh toolkit directory when
recovery is needed.

## Uninstall

```sh
.venv/bin/python -m pip uninstall leonida-qol-toolkit
```

For source-only use, remove the extracted source folder when finished. Both
approaches preserve separate preset data, exports and user configuration.
Deleting user data is a separate, explicit manual action after taking a backup.
There are no game files, shared service entries or native save modifications to
undo. Native install/update/uninstall has not been implemented or tested.

For 0.1→0.2, preset database schema remains 1 and requires no rewrite. Legacy settings read with safe new defaults. User settings files and explicit overrides are preserved; the installer never edits them. Protocol-1 host adapters are unsupported by protocol 2. No native adapter was shipped in either version.
