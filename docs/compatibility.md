# Compatibility and limits

Portable code targets Python 3.11+ with the standard library. Local Linux/Python
3.12 and CI Python 3.11/3.12/3.13 are exercised. Other Python versions, Windows/macOS
runtime execution and an external static type checker were not run. No runtime
dependency or unknown test runner is required.

The Python core's included runtime is synthetic; its identifiers, vehicle classes
and setting units have no game meaning. Unsupported/absent hosts refuse. The
separate [native handling plugin](native-handling.md) targets ViceHook 0.31.0 and
the documented story build timestamp 1794606036, with synchronous SDK get/set,
cooperative entity metadata ownership and readback checks. Its measured mass bands
are independent from the Python reference's abstract vehicle classes. The older
Lua 0.16 add-on is a separate legacy artifact.
Both production SDK adapters now gate gameplay reads/effects because neither
pinned public contract reports a trusted offline story session and epoch. Known
builds/flow or user confirmation do not supply that proof. Settings remain usable;
the full guarded handling/Lua implementations remain for a legitimate future
binding. No production gameplay compatibility is asserted.
Actual game/menu behavior, save compatibility, performance, crash recovery and
other-mod coexistence have not been verified in a live runtime.

Protocol 2 requires an explicit supported world/build/save-schema stamp advertised
by the adapter. Legacy protocol 1, unknown worlds/builds/schemas, online/unknown
mode and unsafe mission/context refuse. Manifest/capability/ownership claims are
trusted adapter assertions, not independent proof. Atomic host revalidation is
mandatory despite preliminary core snapshots.

Configuration schema 1 reads with safe new defaults and exports as schema 2.
Version-1 editable workspaces preserve selected presets and explicit overrides.
Preset database/export schema remains 1, so existing preset data needs no rewrite
or migration. Intent journals have their own schema 1. Unknown newer schemas and
corrupt files are preserved and refused. Upgrades do not touch user settings/data.

The optional core intent journal durably records pre-submit state and successful
receipts, preventing automatic core resubmission after restart. It cannot provide
native host exactly-once semantics, prove a lost command failed, or reconcile an
unknown outcome. Submitted/uncertain records require supported host evidence;
there is no CLI native execute or manual balance-edit shortcut.

Owned appearance/handling restoration is conditional and can remain deferred.
A missing lease reply cannot be reconstructed by the core. A different vehicle
is not modified to clean up the previous vehicle. Stop safely and return to the
owned vehicle when needed. Native durable lease cleanup/crash recovery remains a
host dependency. Other mods' ownership/revisions are preserved conservatively.

Contribution/time scaling applies only to confirmed integer passive deltas.
Story/unknown contributions pass through. Identity/time epoch changes reset
fractional carry without catch-up; less than one unit per channel can be dropped.
Rest cooldown is session state based on natural game time, not proven persistent
native save behavior. No timer, need stat or fuel mechanic is invented.

Input and event helpers are synchronous/caller-driven. Hosts must provide samples
across focus transitions. Callbacks must return promptly; they cannot be preempted.
Python socket creation/connection is blocked in one deterministic demo test, not
at the OS network-namespace layer. No native compatibility or perfection claim
should be inferred from passing portable tests.
