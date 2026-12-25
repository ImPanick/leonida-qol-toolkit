# Contribution and public source export

The [permanent release policy](RELEASE_POLICY.md) governs provenance, external
SDK licensing, offline authorization and every source/binary package. Keep the
gameplay vision and modular architecture while gating only operations without a
documented safe host contract. Review the root [NOTICE](../NOTICE.md) before
contributing API-derived material or changing dependencies.

Keep original code, tests and user/compatibility documentation in the public
tree. Use synthetic fixtures. Do not commit game assets, extracted data, leaked
code, native saves, runtime logs, databases, credentials, archives or private
development records.

Enable the repository's local commit guard after a new checkout:

```sh
git config core.hooksPath .githooks
python3 scripts/check_public.py
```

`.development/` is ignored from the initial commit and export-ignored. Keep
private plans/evidence there. The hook rejects private paths, marked private
Markdown copied into public paths, symlinks, generated formats and unreviewed
public roots. Do not bypass the guard for a real commit. The release tests
deliberately bypass it only in throwaway repositories to verify export-ignore.

To export a clean, committed public source tree:

```sh
python3 scripts/build_source.py --output /path/outside/repository/leonida-qol-toolkit-source.zip
```

The exporter reads committed Git objects, enforces an explicit public path/type
allowlist, rejects private Markdown content and non-regular files, and requires
a clean public working tree. It writes deterministic ZIP metadata and prints a
SHA-256 integrity checksum. It never walks private/untracked working directories.
The output must be a fresh ZIP outside the repository; overwrite is refused.

These controls prevent ordinary staging/export accidents. They cannot prevent a
person from deliberately bypassing hooks or creating arbitrary archives by hand.
Review the exported membership before distribution. The standard package finder
includes only `leonida_qol` and its `py.typed` marker; private working directories
are excluded from package data.

The source exporter creates a local artifact only. GitHub publication is a separate authorized operation after history/privacy/license audits, configured identity verification and local checks. The exporter never pushes, publishes a package or enables native integration.
