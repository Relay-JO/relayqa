"""Infrastructure, the lowest layer (ADR 0008): the mechanisms every module uses, with no business decision.

It imports no module above it. It holds the database and its sessions, the scope, the migrations, the permissions,
the copy and the lookups, the bell's and the security log's writers, the counters, the repeat keys, the attachments'
store, and the signal's dispatcher.
"""
