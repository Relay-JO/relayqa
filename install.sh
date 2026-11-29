#!/bin/sh
# install.sh: install RelayQA on macOS or Linux with one line, with no clone:
#
#   curl -fsSL https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.sh | sh
#
# It writes the tool's folder (the files of `deploy/` and a `.env` with new passwords), starts the tool, opens the browser
# and prints the setup code the first run asks for, in plain lines; Docker's own lines show only when a step fails.
# Settings, each optional: RELAYQA_VERSION (a tool version; the latest by default), RELAYQA_DIR (the folder; `relayqa`
# in the home folder), RELAYQA_PORT (8765), COMPOSE_PROJECT_NAME, RELAYQA_IMAGE, RELAYQA_ARCHIVE (a path or an https
# address of `relayqa-deploy.tar.gz`), RELAYQA_NO_BROWSER (set: do not open it).
#
# The whole install is one function called on the last line, so a download cut short runs nothing. Through a pipe this
# script is the standard input of `sh`: a command that reads the input would eat the rest of it, so every Docker call
# closes its input with `</dev/null`. It runs in dash and in macOS's sh: no bash-only form. install.ps1 is the same
# install for Windows.
relayqa_install() {
  # the repo's address, written once here: this script is downloaded alone. A test holds it equal to product.json's
  source_code="https://github.com/Relay-JO/relayqa"
  slug=${source_code#https://github.com/}

  fail() { printf '%s\n' "$*" >&2; exit 1; }

  # 1. what it needs
  command -v curl >/dev/null 2>&1 || fail "RelayQA needs curl. Install it with your system's package manager, and run the line again."
  command -v docker >/dev/null 2>&1 || fail "RelayQA needs Docker. Install it from https://docs.docker.com/get-started/get-docker/, start it, and run the line again."
  docker info >/dev/null 2>&1 </dev/null || fail "Docker is not running. Start it, wait until 'docker info' answers, and run the line again."
  # 2.19 is the first Compose that takes `--progress quiet`, which this script and relayqa.sh use
  docker compose --progress quiet version >/dev/null 2>&1 </dev/null || fail "RelayQA needs Docker Compose 2.19 or newer ('docker compose'). Update Docker, and run the line again."

  # 2. the folder
  dir=${RELAYQA_DIR:-$HOME/relayqa}
  if [ -f "$dir/.env" ]; then
    fail "RelayQA is installed in $dir already. To update it, run ./relayqa.sh update in that folder."
  fi

  # 3. the data: PostgreSQL keeps the password of its first start, so a new .env over an old volume never connects
  project=${COMPOSE_PROJECT_NAME:-relayqa}
  if docker volume inspect "${project}_pgdata" >/dev/null 2>&1 </dev/null; then
    fail "The data of a tool named $project exists already (the Docker volume ${project}_pgdata), and a new .env cannot open it. Install under another name: set COMPOSE_PROJECT_NAME and run the line again. Remove that volume only when you mean to delete its data."
  fi

  # 4. the tool version
  version=${RELAYQA_VERSION:-}
  if [ -z "$version" ]; then
    version=$(curl --proto '=https' --tlsv1.2 -fsSL "https://api.github.com/repos/$slug/releases/latest" | sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"v\{0,1\}\([^"]*\)".*/\1/p' | head -n 1)
    [ -n "$version" ] || fail "Could not read the latest tool version from GitHub. Set RELAYQA_VERSION to choose one."
  fi
  case "$version" in
    *[!0-9A-Za-z._-]*) fail "The tool version '$version' is not a version." ;;
  esac
  port=${RELAYQA_PORT:-8765}
  case "$port" in
    ''|*[!0-9]*) fail "RELAYQA_PORT '$port' is not a port number." ;;
  esac
  echo "installing $version in $dir"

  # 5. the folder's files
  archive=${RELAYQA_ARCHIVE:-$source_code/releases/download/v$version/relayqa-deploy.tar.gz}
  case "$archive" in
    https://*)
      downloaded=$(mktemp) || fail "Could not make a temporary file."
      trap 'rm -f "$downloaded"' EXIT
      curl --proto '=https' --tlsv1.2 -fsSL -o "$downloaded" "$archive" || fail "Could not download $archive."
      archive=$downloaded ;;
    *://*) fail "The archive must come from https: $archive" ;;
    *) [ -f "$archive" ] || fail "The archive $archive does not exist." ;;
  esac
  tar -tzf "$archive" </dev/null 2>/dev/null | grep -Eq '^(\./)?compose\.yaml$' || fail "The archive $archive holds no compose.yaml."
  mkdir -p "$dir" && tar -xzf "$archive" -C "$dir" </dev/null || fail "Could not unpack $archive into $dir."

  # 6. .env: a password of 32 letters and digits from the system's random source, in a file only its owner reads
  password=$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 32)
  [ "${#password}" -eq 32 ] || fail "Could not make a password."
  image=${RELAYQA_IMAGE:-ghcr.io/$(printf '%s' "$slug" | tr 'A-Z' 'a-z')}
  (
    umask 077
    printf '%s\n' "POSTGRES_USER=relayqa" "POSTGRES_PASSWORD=$password" "POSTGRES_DB=relayqa" \
      "RELAYQA_IMAGE=$image" "RELAYQA_VERSION=$version" "RELAYQA_PORT=$port" > "$dir/.env"
    if [ -n "${COMPOSE_PROJECT_NAME:-}" ]; then printf '%s\n' "COMPOSE_PROJECT_NAME=$COMPOSE_PROJECT_NAME" >> "$dir/.env"; fi
  ) || fail "Could not write $dir/.env."

  # 7. start
  echo "starting RelayQA; the first start downloads its images, which can take a few minutes"
  if ! (cd "$dir" && docker compose --progress quiet up -d --wait --wait-timeout 300 </dev/null); then
    (cd "$dir" && docker compose logs --tail 30 app </dev/null)
    fail "RelayQA did not start. Fix the cause shown above, then run: cd $dir && docker compose up -d --wait"
  fi

  # 8. tell: the code is read from the file the server wrote, since a log line can scroll away
  code=$(cd "$dir" && docker compose exec -T app cat /data/setup-code.txt </dev/null)
  address="http://127.0.0.1:$port"
  [ -n "$code" ] || fail "RelayQA runs at $address, but the setup code could not be read. Read it with: cd $dir && docker compose exec app cat /data/setup-code.txt"
  echo "RelayQA $version runs at $address"
  echo "Create the admin there with the setup code:"
  echo "$code"
  echo "Back up and restore with ./relayqa.sh backup and ./relayqa.sh restore, in $dir"
  if [ -z "${RELAYQA_NO_BROWSER:-}" ]; then
    # only macOS's `open` opens a URL: Debian's `open` is `openvt`
    case "$(uname -s)" in
      Darwin) open "$address" >/dev/null 2>&1 </dev/null ;;
      *) if command -v xdg-open >/dev/null 2>&1; then (xdg-open "$address" >/dev/null 2>&1 </dev/null &); fi ;;
    esac
  fi
}

relayqa_install
