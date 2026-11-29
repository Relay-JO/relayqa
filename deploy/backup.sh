#!/bin/bash
# backup.sh: the one home of the backup's logic. It runs inside the `backup` service (compose.yaml), on the database's
# own image, so pg_dump and pg_restore match the server. The host scripts (relayqa.sh, relayqa.ps1) call one step at a
# time; a container cannot stop and start `app`, so they do that.
#
#   create          write one backup into /backups
#   check FILE      refuse a backup this tool cannot restore; print its time and its projects
#   restore FILE    restore the dump into a second database and the attachments into a folder beside the tool's;
#                   only when both are whole, swap them in for the tool's database and attachments
#   verify FILE     fail unless the counts now equal the backup's manifest
#
# FILE is a name inside /backups. Exit codes: 0 done, 2 refused (a backup that does not fit, or one that could not be
# restored beside the tool's data: nothing was changed), 1 a step failed.
set -euo pipefail

FORMAT=relayqa-backup
FORMAT_VERSION=1
BACKUPS=/backups
# the line the snapshot's session prints after each answer, so `ask` knows where an answer ends
END=__relayqa_answer_end__
# where a restore builds the backup's attachments, on the attachments' own volume, so the swap is moves; no backup holds it
INCOMING_FILES=/data/.restore

refuse() { echo "$*" >&2; exit 2; }
fail() { echo "backup failed: $*" >&2; exit 1; }

# Read the one-line JSON counts of every project, as `backup-counts.sql` answers them.
counts() { psql -X -q -tA -v ON_ERROR_STOP=1 -f /backup-counts.sql; }

# Print the projects of a JSON array as aligned lines.
print_projects() {
  local lines
  lines=$(psql -X -q -tA -v ON_ERROR_STOP=1 -v p="$1" <<'SQL'
SELECT format('  %s  checks %s  tickets %s  events %s', v->>'slug', v->>'checks', v->>'tickets', v->>'events')
FROM jsonb_array_elements(:'p'::jsonb) AS e(v);
SQL
  )
  echo "${lines:-  (no projects)}"
}

# Run one statement in the snapshot's session; its output goes to ANSWER.
ask() {
  printf '%s\n\\echo %s\n' "$1" "$END" >&"${SESSION[1]}"
  ANSWER=""
  local line
  while IFS= read -r line <&"${SESSION[0]}"; do
    [ "$line" = "$END" ] && return 0
    ANSWER+="${ANSWER:+$'\n'}$line"
  done
  fail "the snapshot's session ended"
}

# What the script's exit removes: the scratch folder and a half-written backup. Global, since the trap runs after `create`.
work=""
partial=""
cleanup() { [ -z "$work" ] || rm -rf "$work"; [ -z "$partial" ] || rm -f "$partial"; }
trap cleanup EXIT

create() {
  local final stamp snapshot revision version projects created
  work=$(mktemp -d)
  mkdir -p "$BACKUPS"
  # a half-written file never keeps its valid name: the tar is written as .partial and renamed last
  stamp=$(date -u +%Y%m%d-%H%M%SZ)
  while [ -e "$BACKUPS/relayqa-backup-$stamp.tar" ]; do sleep 1; stamp=$(date -u +%Y%m%d-%H%M%SZ); done
  final="$BACKUPS/relayqa-backup-$stamp.tar"
  partial="$final.partial"
  # One read-only transaction, held open while the counts are read and pg_dump dumps the same state: a write committed
  # between them is in neither, so the manifest describes the dump.
  coproc SESSION { psql -X -q -tA -v ON_ERROR_STOP=1; }
  ask "BEGIN ISOLATION LEVEL REPEATABLE READ, READ ONLY;"
  ask "SELECT pg_export_snapshot();"
  snapshot=$ANSWER
  [[ $snapshot =~ ^[0-9A-F]+-[0-9A-F]+-[0-9]+$ ]] || fail "the database returned no snapshot id: $snapshot"
  ask "SELECT version_num FROM alembic_version;"
  revision=$ANSWER
  ask "SHOW server_version_num;"
  version=$ANSWER
  ask '\i /backup-counts.sql'
  projects=$ANSWER
  created=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  pg_dump -Fc --snapshot="$snapshot" -f "$work/db.dump"
  exec {SESSION[1]}>&-
  wait "$SESSION_PID"
  # the attachments after the database: an attachment's file is written before its row, so every saved row finds its file
  tar -C /data --exclude="./${INCOMING_FILES##*/}" -cf "$work/files.tar" .
  pg_restore --list "$work/db.dump" > /dev/null
  printf '{\n  "format": "%s",\n  "format_version": %s,\n  "created_at": "%s",\n  "schema_revision": "%s",\n  "postgres_server_version": "%s",\n  "projects": %s\n}\n' \
    "$FORMAT" "$FORMAT_VERSION" "$created" "$revision" "$version" "$projects" > "$work/manifest.json"
  tar -C "$work" -cf "$partial" manifest.json db.dump files.tar
  mv "$partial" "$final"
  echo "backup: backups/${final##*/} ($(stat -c %s "$final") bytes)"
  print_projects "$projects"
}

# Read a backup's manifest into MANIFEST, and refuse a file that is not this tool's.
read_manifest() {
  local path=$BACKUPS/$1
  [ -f "$path" ] || refuse "put the file in backups/ first"
  MANIFEST=$(tar -xOf "$path" manifest.json 2>/dev/null) || refuse "not a backup of this tool: no manifest.json"
  [ "$(jq_sql "SELECT :'m'::jsonb->>'format';" 2>/dev/null)" = "$FORMAT" ] || refuse "not a backup of this tool: no readable manifest"
}

# Run one statement that reads the manifest (:'m'), the revisions the code knows (:'s') and the current counts (:'c').
jq_sql() {
  psql -X -q -tA -v ON_ERROR_STOP=1 -v m="$MANIFEST" -v s="${RELAYQA_SCHEMA:-null}" -v c="${CURRENT:-null}" <<<"$1"
}

check() {
  local revision made_on server_major
  read_manifest "$1"
  [ "$(jq_sql "SELECT :'m'::jsonb->>'format_version';")" = "$FORMAT_VERSION" ] \
    || refuse "not a backup this version reads: format version $(jq_sql "SELECT :'m'::jsonb->>'format_version';")"
  [ -n "${RELAYQA_SCHEMA:-}" ] || fail "RELAYQA_SCHEMA is not set: the host script gives the revisions the server knows"
  revision=$(jq_sql "SELECT :'m'::jsonb->>'schema_revision';")
  [ "$(jq_sql "SELECT :'m'::jsonb->>'schema_revision' IN (SELECT jsonb_array_elements_text(:'s'::jsonb->'known'));")" = t ] \
    || refuse "the backup comes from a newer version of the tool ($revision); update the tool first"
  # pg_restore reads a dump of its own major version or an older one, never a newer one
  # the manifest's text goes through SQL, never into the shell's arithmetic, which would run a command written in it
  made_on=$(jq_sql "SELECT (:'m'::jsonb->>'postgres_server_version')::int / 10000;" 2>/dev/null) \
    || refuse "not a backup of this tool: the manifest names no PostgreSQL version"
  server_major=$(( $(psql -X -q -tA -c "SHOW server_version_num") / 10000 ))
  [ "$made_on" -le "$server_major" ] \
    || refuse "the backup comes from PostgreSQL $made_on, and this tool runs PostgreSQL $server_major; update the db image first"
  echo "backup of $(jq_sql "SELECT :'m'::jsonb->>'created_at';"), schema revision $revision"
  print_projects "$(jq_sql "SELECT :'m'::jsonb->'projects';")"
}

# Drop the databases and remove the folder a restore builds beside the tool's data: one killed half-way leaves them.
# A database that is not there is the usual case, so PostgreSQL's notice of it stays off the admin's screen.
remove_beside() {
  PGOPTIONS="-c client_min_messages=warning" dropdb --force --if-exists "$1"
  PGOPTIONS="-c client_min_messages=warning" dropdb --force --if-exists "$2"
  rm -rf "$INCOMING_FILES"
}

restore() {
  local path=$BACKUPS/$1 incoming=${PGDATABASE}_restore replaced=${PGDATABASE}_replaced
  [ -f "$path" ] || refuse "put the file in backups/ first"
  remove_beside "$incoming" "$replaced"
  # 1. beside the tool's data, which nothing here touches: a backup that fails to restore whole changes nothing
  if ! { createdb "$incoming" \
      && tar -xOf "$path" db.dump | pg_restore -d "$incoming" --no-owner --exit-on-error \
      && mkdir "$INCOMING_FILES" \
      && tar -xOf "$path" files.tar | tar -C "$INCOMING_FILES" -xf -; }; then
    remove_beside "$incoming" "$replaced"
    refuse "the backup could not be restored; nothing was changed"
  fi
  # 2. the swap. The two renames are one transaction: the tool's name always names one whole database. A failure here
  # exits 1, never 2: psql exits 2 on a lost connection, and the host scripts read 2 as "nothing was changed".
  psql -X -q -d postgres -v ON_ERROR_STOP=1 -v live="$PGDATABASE" -v incoming="$incoming" -v replaced="$replaced" \
    > /dev/null <<'SQL' || fail "the databases' swap did not end"
SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity WHERE datname = :'live' AND pid <> pg_backend_pid();
BEGIN;
ALTER DATABASE :"live" RENAME TO :"replaced";
ALTER DATABASE :"incoming" RENAME TO :"live";
COMMIT;
SQL
  dropdb --force "$replaced"
  find /data -mindepth 1 -maxdepth 1 ! -path "$INCOMING_FILES" -exec rm -rf {} +
  find "$INCOMING_FILES" -mindepth 1 -maxdepth 1 -exec mv -t /data {} +
  rmdir "$INCOMING_FILES"
}

verify() {
  read_manifest "$1"
  CURRENT=$(counts)
  echo "restored:"
  print_projects "$CURRENT"
  [ "$(jq_sql "SELECT :'m'::jsonb->'projects' = :'c'::jsonb;")" = t ] || fail "the restored counts differ from the backup's manifest"
  echo "the restored counts match the backup"
}

case "${1:-}" in
  create) create ;;
  check) check "${2:?name the backup file}" ;;
  restore) restore "${2:?name the backup file}" ;;
  verify) verify "${2:?name the backup file}" ;;
  *) refuse "usage: backup.sh create | check FILE | restore FILE | verify FILE" ;;
esac
