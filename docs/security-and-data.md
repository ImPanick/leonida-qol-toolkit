# Security, privacy and data integrity

The core has no networking, telemetry, game discovery, native file access, native
save editing, runner modification or online actions. Runtime implementations are
trusted code; Python typing/manifests do not sandbox a malicious adapter.

Toolkit data stays in a dedicated user-selected folder. New database/config files
use owner-only permissions on the tested Linux platform. Database paths refuse
symbolic links through any ancestor, parent traversal, non-regular targets and
files over 16 MiB. SQLite uses full synchronous transactions and trusted schema
off; unknown schema, triggers/views and failed integrity checks refuse. Settings
use bounded strict JSON, reject duplicate/non-finite/unknown fields, and create
fresh files exclusively. Existing config files are never overwritten.

Preset imports validate before a transaction, with count/byte/slot/name bounds.
Single-record reads use the database key rather than decoding the full catalog.
Optimistic updates compare the expected preset inside the same write transaction.
SQLite backups use a fresh destination and verify integrity; JSON export/import
is the portable recovery path. Corrupt/newer sources are preserved, not repaired
destructively. Physical power-loss fault injection is not performed.

Intent state and receipts are transactional. Submitted is durable before calling
the host. Receipt-recording failure after a possible commit is an unknown outcome;
new requests block and the command is not retried. This protects core intent
integrity without pretending the native transaction is proven. Journal files
contain monetary intent/receipt details and profile/world identifiers; keep them
local unless you choose to share them. Diagnostic events contain identity metadata,
not an arbitrary private payload/balance bag, and are bounded in memory.

The source exporter reads reviewed committed Git objects through a path/type
allowlist and rejects private Markdown content and non-regular files. Private
`.development/` records are ignored from the initial commit, export-ignored and
blocked by the local commit hook. The public ZIP excludes private docs, databases,
logs, caches, game assets and Git history. Manually bypassing all these controls
with arbitrary filesystem tools is outside this guarded workflow.

Native safety still requires truthful offline/mission/world/ownership signals,
atomic commands, exact game rules and persistent host reconciliation. No local
policy can establish those facts without a legitimate supported API. No security
assessment here establishes native game or operating-system security.
