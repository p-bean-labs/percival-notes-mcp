#!/usr/bin/env bash
# Qualify the direct execution profile of the Notes image.
#
# It measures the lifecycle of the container (startup, EOF, SIGTERM, SIGINT
# and an interrupted write) and exercises the refusals of the vault: a bind
# source that does not exist, a container without the vault mount, a
# read-only bind and an internal path that is a symbolic link.
#
#     bash scripts/docker-profile-probe.sh IMAGE
#
# The fixture is synthetic and disposable. It never touches a real vault:
# the bind source is created by this script and removed with it.
set -euo pipefail

image=${1:?usage: docker-profile-probe.sh IMAGE}

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_root"

fail() {
    printf 'docker-profile-probe: %s\n' "$1" >&2
    exit 1
}

command -v docker >/dev/null || fail "docker is required"
command -v python3 >/dev/null || fail "python3 is required"
docker image inspect "$image" >/dev/null 2>&1 || fail "the image $image is not available locally"

# --------------------------------------------------------------------------
# The disposable vault. Its path and its owner are known before it is
# mounted: the container identity owns the tree, the operator owns the
# parent.
# --------------------------------------------------------------------------
fixture=$(mktemp -d "${TMPDIR:-/tmp}/notes-profile-probe.XXXXXX")
cleanup() {
    docker run --rm --pull=never --user=0:0 --read-only \
        --mount "type=bind,src=$fixture,dst=/work" --entrypoint sh "$image" \
        -c "chown -R $(id -u):$(id -g) /work && chmod -R u+rwx /work" >/dev/null 2>&1 || true
    rm -rf "$fixture"
}
trap cleanup EXIT

# A symbolic link inside the vault, created before the ownership changes.
ln -s target.md "$fixture/alias.md"

docker run --rm --pull=never --user=0:0 --read-only \
    --mount "type=bind,src=$fixture,dst=/work" --entrypoint chown "$image" \
    65532:65532 /work >/dev/null
printf 'docker-profile-probe: image=%s id=%s\n' \
    "$image" "$(docker image inspect "$image" --format '{{.Id}}')"
printf 'docker-profile-probe: fixture=%s owner=%s\n' \
    "$fixture" "$(stat -c '%u:%g' "$fixture")"

# --------------------------------------------------------------------------
# 1. The refusals. Every refusal keeps stdout empty and explains itself on
#    stderr.
# --------------------------------------------------------------------------
out=$(mktemp)
err=$(mktemp)
trap 'rm -f "$out" "$err"; cleanup' EXIT

# 1.1 The Engine refuses a bind source that does not exist.
if docker run --rm --pull=never \
    --mount "type=bind,src=$fixture/missing,dst=/vault" "$image" >"$out" 2>"$err"; then
    fail "the Engine accepted a bind source that does not exist"
fi
grep -q "does not exist" "$err" || fail "unexpected Engine refusal: $(cat "$err")"
[ ! -s "$out" ] || fail "the Engine refusal wrote to stdout"
printf 'docker-profile-probe: refusal=missing-bind-source ok\n'

# 1.2 The entrypoint refuses to start without the vault mount.
if docker run --rm --pull=never "$image" >"$out" 2>"$err"; then
    fail "the entrypoint started without the vault mount"
fi
grep -q "must be a mounted directory" "$err" || fail "unexpected refusal: $(cat "$err")"
[ ! -s "$out" ] || fail "the entrypoint refusal wrote to stdout"
printf 'docker-profile-probe: refusal=no-mount ok\n'

# 1.3 The entrypoint refuses a read-only bind.
if docker run --rm --pull=never \
    --mount "type=bind,src=$fixture,dst=/vault,readonly" "$image" >"$out" 2>"$err"; then
    fail "the entrypoint started with a read-only vault"
fi
grep -q "not readable and writable" "$err" || fail "unexpected refusal: $(cat "$err")"
[ ! -s "$out" ] || fail "the entrypoint refusal wrote to stdout"
printf 'docker-profile-probe: refusal=readonly-bind ok\n'

# 1.4 The entrypoint refuses an internal path that is a symbolic link. The
#     link is inside the fixture: a link as the bind source would be
#     resolved by the Engine.
if docker run --rm --pull=never \
    --env PERCIVAL_NOTES_VAULT_PATH=/vault/alias.md \
    --mount "type=bind,src=$fixture,dst=/vault" "$image" >"$out" 2>"$err"; then
    fail "the entrypoint started with a symbolic link as the vault"
fi
grep -q "must be a mounted directory" "$err" || fail "unexpected refusal: $(cat "$err")"
[ ! -s "$out" ] || fail "the entrypoint refusal wrote to stdout"
printf 'docker-profile-probe: refusal=symlink-path ok\n'

rm -f "$out" "$err"
trap cleanup EXIT

# --------------------------------------------------------------------------
# 2. The lifecycle: startup, EOF, SIGTERM, SIGINT and an interrupted write.
# --------------------------------------------------------------------------
python3 scripts/notes_container.py lifecycle --image "$image" --fixture "$fixture"
python3 scripts/notes_container.py controls --image "$image"

printf 'docker-profile-probe: passed for %s\n' "$image"
