# Installation, update and uninstall

The native handling plugin, portable Python tools and legacy Lua display add-on
are separate artifacts. The Python installer does not install game plugins.
Python 3.11+/stdlib run the offline tools; full tests also need Git, a trusted
C++17 `g++` compiler and Lua 5.4 shared library (Ubuntu: `liblua5.4-0`).

## Native handling plugin

See [native installation, controls and build](native-handling.md). Use ViceHook
0.31.0 with ViceMenu. From a passing native CI artifact, copy only
`LeonidaQoL.asi` into `mods`, then reload plugins. Preserve `LeonidaQoL.ini` on
update. Restore owned handling before reload or uninstall; close the game before
removing this plugin. INI/import/export files are user data and can be retained.
The plugin does not install or patch game files or native saves.

## Legacy ViceHook 0.16 Lua add-on

Use ViceHook **0.16.0** with ViceMenu. Copy `game/vicehook/leonida_qol` from the
source into the hook's `mods/scripts/leonida_qol` folder, then reload Lua mods.
Alternatively, extract the add-on ZIP's `scripts/leonida_qol` into `mods`.
Open **ViceMenu → Lua mods → Leonida QoL**; every feature starts off.

Before updating, back up this mod's `store.json`. Replace only its four Lua files,
`manifest.ini` and optional `LICENSE`; keep `store.json`. Its config and parking
records are mod-local and separate from native saves and Python toolkit data.
Unknown versions or corrupt records are preserved and refused. For recovery,
disable the mod and keep a copy before manually moving its own store aside.

To uninstall, remove only this mod's Lua files, manifest and optional license,
then reload Lua mods. Keep its `store.json` to retain choices and parking places.
Never delete the shared `scripts` directory or another mod's files. See
[integration evidence](vicehook-integration.md) for the target and runtime limits.

To build the add-on ZIP from source:

```sh
python3 scripts/package_vicehook.py --output /path/outside/repository/leonida-qol-game.zip
```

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
The Python installer creates no game files or shared service entries.

For 0.1→0.4, the Python preset database remains schema 1 and requires no rewrite.
Legacy settings read with safe new defaults. User settings files and explicit
overrides are preserved. Protocol-1 host adapters are unsupported by protocol 2.
The Lua add-on does not implement the Python mutation protocol.
