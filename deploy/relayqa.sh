#!/bin/sh
# relayqa.sh: the admin's commands for the tool in this folder (macOS / Linux):
#
#   ./relayqa.sh backup
#   ./relayqa.sh restore backups/<file> [--yes]
#   ./relayqa.sh update [VERSION]
#
# The logic of a backup is backup.sh, run in the `backup` service. This script does what a container cannot: it asks the
# server which revisions it knows, asks before it replaces anything, and stops and starts `app`. `update` starts only on
# a healthy tool: it pulls the new image (a version with no image stops it before anything changes), stops `app`, backs
# up, moves the new tool version's files over this folder's, names the version in `.env` and starts it; the latest
# version by default. A failure after the files began to move goes back by itself: the previous files and version, and a
# restore of that backup. RELAYQA_ARCHIVE (a path or an https address of `relayqa-deploy.tar.gz`) takes the files from
# there instead. Each command prints what it does in plain lines; Docker's own lines show only when a step fails.
# Exit codes: 0 done, 2 refused (no file, not "yes", a backup that does not fit or cannot be restored whole, an archive
# with no compose.yaml, a tool that is not healthy; nothing was changed),
# 1 a step failed.
cd "$(dirname "$0")" || exit 1

# the repo's address, written once here: this script runs alone in the tool's folder. A test holds it equal to product.json's
source_code="https://github.com/Relay-JO/relayqa"
# the docs site's page that tells what to do when going back fails, on GitHub Pages: <owner, lower case>.github.io/<repo>
repo_path=${source_code#https://github.com/}
update_page="https://$(printf '%s' "${repo_path%%/*}" | tr '[:upper:]' '[:lower:]').github.io/${source_code##*/}/guide/run-the-tool#after-an-update"

refuse() { echo "$*" >&2; exit 2; }
fail() { echo "$*" >&2; exit 1; }
# `docker compose` with no line of its progress: what a container says shows, and Docker's own error when a command fails.
compose() { docker compose --progress quiet "$@"; }
# One step of backup.sh, in the `backup` service.
step() { compose run --rm -T backup "$@"; }

# Give `check` the revisions the code of the version `.env` names knows: it refuses a backup that holds a newer one.
read_schema() {
  schema=$(compose run --rm -T app python -m app.cli schema) || return 1
  RELAYQA_SCHEMA=$(printf '%s\n' "$schema" | tail -n 1)
  export RELAYQA_SCHEMA
}

# Replace the tool's data with a backup that passed `check`: stop `app`, restore, start it, and compare the counts.
# Returns 0 done, 2 refused with the tool's data as it was, 1 a step failed.
restore_backup() {
  compose stop app || return 1
  step restore "$1"
  case $? in
    0) ;;
    2) return 2 ;;
    *) return 1 ;;
  esac
  compose up -d --wait --wait-timeout 300 || return 1
  step verify "$1" || return 1
}

# Name a tool version in `.env`: one line changes, and the file keeps its mode, since the new text is written into it.
write_env_version() {
  (umask 077; sed "s/^RELAYQA_VERSION=.*/RELAYQA_VERSION=$1/" .env > .env.update) || return 1
  cat .env.update > .env || return 1
  rm -f .env.update
}

# Go back from an update that failed: put the previous files back (remove what the update added), name the previous
# version in `.env`, and restore the backup the update wrote, which stops `app` first. No question: the backup is seconds
# old and the update's own. The files come first: Compose runs no command on a `compose.yaml` it refuses. Reads $current
# and $backup.
undo_update() {
  for path in .update/added/*; do
    [ -e "$path" ] || continue
    rm -rf "./${path##*/}" || return 1
  done
  for path in .update/old/*; do
    [ -e "$path" ] || continue
    rm -rf "./${path##*/}" && mv "$path" "./${path##*/}" || return 1
  done
  write_env_version "$current" || return 1
  read_schema </dev/null || return 1
  step check "$backup" </dev/null || return 1
  restore_backup "$backup" </dev/null
}

# End an update that failed after its files began to move: the app's log first, since it says why, then the way back,
# whose own lines show only when it fails. Reads $target, $current and $backup; exits 1.
go_back() {
  docker compose logs --tail 30 app </dev/null
  if said=$(undo_update 2>&1); then
    echo "$target did not start; RelayQA runs $current again, with your data as it was" >&2
  else
    printf '%s\n' "$said" >&2
    # previous files that did not return stay in .update/old for the admin
    [ -z "$(ls .update/old 2>/dev/null)" ] || keep=1
    echo "$target did not start, and going back to $current failed: follow $update_page with backups/$backup" >&2
  fi
  exit 1
}

case "${1:-}" in
  backup)
    mkdir -p backups
    echo "backing up every project and attachment:"
    step create || exit $?
    echo "Copy the file to a place outside this machine."
    exit 0
    ;;
  restore)
    shift
    file=""
    yes=0
    for arg in "$@"; do
      case "$arg" in
        --yes) yes=1 ;;
        *) file=$arg ;;
      esac
    done
    # the file is read inside the `backup` service, which sees `backups/` alone
    file=$(printf '%s' "$file" | tr '\\' '/')
    file=${file#./}
    case "$file" in
      backups/?*) name=${file#backups/} ;;
      *) refuse "put the file in backups/ first" ;;
    esac
    case "$name" in
      */*) refuse "put the file in backups/ first" ;;
    esac
    [ -f "backups/$name" ] || refuse "put the file in backups/ first"
    read_schema || exit 1
    step check "$name" || exit $?
    if [ "$yes" = 0 ]; then
      printf 'This replaces every project and every attachment in this tool. Type yes to go on: '
      read -r answer
      [ "$answer" = yes ] || refuse "nothing was changed"
    fi
    echo "before anything is replaced, a backup of what the tool holds now:"
    step create || exit $?
    echo "restoring; RelayQA stops until it ends"
    restore_backup "$name"
    case $? in
      0) ;;
      # refused before the swap: the tool's data is as it was, so the tool starts on it again
      2) compose up -d --wait --wait-timeout 300 || fail "nothing was changed, but app did not start again: docker compose up -d"
         refuse "the tool runs again on the data it had" ;;
      *) fail "a step failed: restore the backup above to return to what the tool held" ;;
    esac
    echo "RelayQA runs on the restored data. Hard-refresh the browser (Ctrl+F5)."
    exit 0
    ;;
  update)
    shift
    [ "$#" -le 1 ] || refuse "usage: ./relayqa.sh update [VERSION]"
    # 1. the target
    current=$(sed -n 's/^RELAYQA_VERSION=\(.*\)$/\1/p' .env 2>/dev/null | head -n 1 | tr -d '\r ')
    [ -n "$current" ] || refuse "no RELAYQA_VERSION in .env: run this in the tool's folder"
    # an `app` container must be healthy: between two restarts it reads running and not unhealthy, so anything else is
    # refused. What runs wins over `.env`: the way back is to the version that runs. No container: it was stopped by hand.
    state=$(docker compose ps app --format '{{.Image}}|{{.State}}|{{.Health}}' </dev/null 2>/dev/null | head -n 1)
    case "$state" in
      ""|*"|running|healthy") ;;
      *) refuse "RelayQA is not healthy, so nothing was updated: wait until it runs, or read: docker compose logs app" ;;
    esac
    running_image=${state%%|*}
    case "$running_image" in *:*) current=${running_image##*:} ;; esac
    target=${1:-}
    if [ -z "$target" ]; then
      slug=${source_code#https://github.com/}
      target=$(curl --proto '=https' --tlsv1.2 -fsSL "https://api.github.com/repos/$slug/releases/latest" | sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"v\{0,1\}\([^"]*\)".*/\1/p' | head -n 1)
      [ -n "$target" ] || fail "Could not read the latest tool version from GitHub. Name one: ./relayqa.sh update VERSION"
    fi
    case "$target" in
      *[!0-9A-Za-z._-]*) refuse "The tool version '$target' is not a version." ;;
    esac
    if [ "$target" = "$current" ]; then
      echo "$target runs already"
      exit 0
    fi
    # 2. the files: unpacked inside this folder, so the swap is a rename and this running script keeps its old copy.
    # .update/new holds the new version's files; .update/old, the folder's files they replace, until the new version
    # runs; .update/added, a mark for each file the folder did not hold.
    archive=${RELAYQA_ARCHIVE:-$source_code/releases/download/v$target/relayqa-deploy.tar.gz}
    downloaded=""
    keep=""
    trap '[ -n "$keep" ] || rm -rf .update; [ -z "$downloaded" ] || rm -f "$downloaded"' EXIT
    case "$archive" in
      https://*)
        downloaded=$(mktemp) || fail "Could not make a temporary file."
        curl --proto '=https' --tlsv1.2 -fsSL -o "$downloaded" "$archive" || fail "Could not download $archive."
        archive=$downloaded ;;
      *://*) refuse "The archive must come from https: $archive" ;;
      *) [ -f "$archive" ] || refuse "The archive $archive does not exist." ;;
    esac
    tar -tzf "$archive" </dev/null 2>/dev/null | grep -Eq '^(\./)?compose\.yaml$' || refuse "The archive $archive holds no compose.yaml."
    rm -rf .update && mkdir -p .update/new .update/old .update/added && tar -xzf "$archive" --no-same-owner -C .update/new </dev/null || fail "Could not unpack $archive."
    # the image, before anything changes: a tool version with no image stops here
    new_image=$(RELAYQA_VERSION=$target docker compose config --images </dev/null 2>/dev/null | grep -e ":$target\$" | tail -n 1)
    [ -n "$new_image" ] || fail "Could not read the image name from compose.yaml and .env. Nothing was changed."
    echo "updating RelayQA from $current to $target"
    if ! docker image inspect "$new_image" >/dev/null 2>&1 </dev/null; then
      said=$(docker pull "$new_image" </dev/null 2>&1) || { printf '%s\n' "$said" >&2; fail "Could not pull $new_image. Nothing was changed."; }
    fi
    # 3. `app` stops before the backup: a write taken after the backup would be in neither it nor the data after a way back
    echo "RelayQA stops while it updates; first, a backup of what it holds:"
    compose stop app </dev/null || fail "Could not stop RelayQA. Nothing was updated."
    # the backup, by the same step `backup` runs; its file name is what the way back restores
    mkdir -p backups
    made=$(step create </dev/null)
    ended=$?
    [ -z "$made" ] || printf '%s\n' "$made"
    backup=$(printf '%s\n' "$made" | sed -n 's#^backup: backups/\(relayqa-backup-[^ ]*\.tar\) .*#\1#p' | tail -n 1)
    if [ "$ended" != 0 ] || [ -z "$backup" ]; then
      # nothing changed yet: the container that ran starts again as it was
      [ -z "$state" ] || compose start app </dev/null || fail "The backup failed. Nothing was updated, and RelayQA did not start again: docker compose up -d"
      echo "The backup failed. Nothing was updated." >&2
      [ "$ended" != 0 ] || ended=1
      exit "$ended"
    fi
    # From here a failure goes back by itself.
    # 4. the swap: the files only, never .env or backups/ (a glob skips dotfiles, but a name here holds it)
    for path in .update/new/*; do
      name=${path#.update/new/}
      case "$name" in backups|.env) continue ;; esac
      [ -e "$path" ] || continue
      if [ -e "./$name" ]; then
        mv "./$name" ".update/old/$name" || go_back
      else
        : > ".update/added/$name" || go_back
      fi
      mv "$path" "./$name" || go_back
    done
    # 5. .env: one line changes
    write_env_version "$target" || go_back
    # 6. start
    echo "starting $target"
    compose up -d --wait --wait-timeout 300 </dev/null || go_back
    # 7. tell: the version is what the server says it is
    address=$(docker compose port app 8765 </dev/null)
    running=$(curl -fsS "http://$address/api/health" | sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')
    [ -n "$running" ] || fail "RelayQA started on $target, but its version could not be read from http://$address/api/health"
    echo "updated from $current; the server runs $running"
    echo "Hard-refresh the browser (Ctrl+F5) so it drops the old pages."
    exit 0
    ;;
  *)
    refuse "usage: ./relayqa.sh backup | restore backups/<file> [--yes] | update [VERSION]"
    ;;
esac
