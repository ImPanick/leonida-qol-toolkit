# Permanent development and release guardrails

Keep the modular gameplay vision and independently editable features. A missing
safe API gates the affected operation; it does not justify deleting its portable
implementation, settings or design. Repository names and existing branch histories
are retained. The concise README presents player benefits and truthful status;
legal and engineering detail belongs here and in the root NOTICE.

## Provenance and scope

- Accept independently authored code, original artwork, synthetic fixtures and
  documented public API references. Review inbound contributions for authorship,
  license, source, secrets and applicable attribution before inclusion.
- Never include game assets, extracted data, proprietary or leaked code, game
  executables, saves, runtime loaders, DRM bypasses, anti-cheat circumvention or
  online gameplay features. Do not inspect proprietary files to fill API gaps.
- ViceHook/ViceMenu remain external prerequisites. Do not bundle, download through
  an installer, or silently replace their runtime. Project-owned `LeonidaQoL.asi`
  is an add-on, not a permitted exception for third-party loaders or DLLs.
- MIT applies to original project code/art only. Keep the scoped [NOTICE](../NOTICE.md),
  pinned SDK MIT notice, NativeDB CC BY 4.0 attribution and applicable compiler
  runtime notices. The approved inventory is `scripts/license_inventory.json`.
  A new dependency or copied excerpt requires a provenance/license review and an
  explicit inventory/allowlist change; do not relicense it under MIT.
- Public attribution for this project uses ImPanick and the verified GitHub
  no-reply identity. Private development records stay in ignored `.development/`.

## Runtime authorization

Only a documented, trusted host report of a current **offline story session**,
with a stable session epoch, can authorize gameplay reads or effects. A player's
confirmation, a settings flag, a known executable timestamp, resolved natives,
`gameStoryKnown` or a readable story-flow controller is not proof of that mode.
Recheck authorization at each native/export boundary. Online, unknown, transition,
lost capability and changed session epoch stop further gameplay calls immediately.
Invalidate previews and defer owned cleanup until the same authorized session
and safe context return. Never restore into another session or overwrite another
mod's contribution. Unload cannot promise cleanup when authority is unavailable.

The documented ViceHook 0.31.0 and 0.16.0 contracts do not expose that session
authority. The production authorization provider therefore reports unknown:
native handling and legacy Lua world reads/draws/markers are gated. Their complete
implementations, settings and portable workflows remain. Original fixtures supply
a typed test authority solely in the harness; this is not a new ViceHook export,
supported game binding or live-runtime evidence. A future binding needs public API
documentation, real host provenance, revocation/epoch semantics and authorized
runtime validation. No guessed native ID or user opt-in substitutes for it.

## Packaging and CI

1. Audit public Git paths, content, history, MIT attribution and original artwork.
   Keep the existing four README sections/banner, appending only the compact legal
   footer. Test the actual CLI, Lua entry point and native script/menu path.
2. Use deterministic allowlists for public source, wheel, legacy Lua and compiled
   beta artifacts. Reject path traversal, links, duplicate/case-colliding members,
   unexpected binaries, archives and unreviewed files. Do not classify this
   project's reviewed ASI as a forbidden game executable.
3. Build native code against the pinned public headers without any runtime loader
   download. Inspect the x64 PE imports statically: only the reviewed Windows C
   runtime/system imports and external `ViceHook.dll` contract are permitted.
4. Stage every applicable notice automatically and verify it byte-for-byte before
   upload. Emit a manifest with hashes, exact SDK/architecture/import metadata and
   `live_game_verified: false`; it is an integrity record, not a signature or proof
   of legality. Audit the resulting uploaded ZIP and retain the evidence privately.
5. CI must exercise missing/online/unknown/transition/revoked authorization and
   mid-operation loss with no further host effects, plus supported deferred cleanup,
   package rejection fixtures and build/install/upgrade/uninstall/clean extraction.
   Report exactly what was verified. Do not promote fixture success as a playable
   or live-tested release.

Older downloadable beta artifacts predate explicit NativeDB attribution. They
contain the project ASI, project MIT, SDK MIT and `THIRD_PARTY.md`, but lack the
new scoped NOTICE/CC BY text and complete runtime notice set. Do not silently
delete or replace them. Record their IDs and hashes privately, identify the gap,
and direct new downloads to audited builds. The prior review found no obvious
direct redistribution of Rockstar intellectual property; that observation and
these guardrails do not establish immunity from legal claims.
