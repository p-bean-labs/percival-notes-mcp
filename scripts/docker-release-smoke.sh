#!/usr/bin/env bash
# Release gate for the Notes image: identity, public contract, effective
# container profile and persistence across a container recreation.
#
# The shared publish job calls it with the local tag and the version read
# from pyproject.toml:
#
#     bash scripts/docker-release-smoke.sh "$LOCAL_TAG" "$VERSION"
#
# It needs only docker and the Python standard library, so it runs after a
# plain checkout, without the MCP SDK and without the host toolchain. The
# protocol is spoken directly over the container's stdio.
set -euo pipefail

image=${1:?usage: docker-release-smoke.sh IMAGE VERSION}
version=${2:?usage: docker-release-smoke.sh IMAGE VERSION}

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_root"

fail() {
    printf 'docker-release-smoke: %s\n' "$1" >&2
    exit 1
}

expect() {
    local label=$1 observed=$2 expected=$3
    if [ "$observed" != "$expected" ]; then
        fail "$label is $observed, expected $expected"
    fi
}

# Docker renders an absent map as `null` and an empty one as `{}`.
expect_empty_map() {
    local label=$1 observed=$2
    case "$observed" in
        null|\{\}) ;;
        *) fail "$label is $observed, expected no entries" ;;
    esac
}

command -v docker >/dev/null || fail "docker is required"
command -v python3 >/dev/null || fail "python3 is required"
docker image inspect "$image" >/dev/null 2>&1 || fail "the image $image is not available locally"

# --------------------------------------------------------------------------
# 1. Image identity. The version is a label, never an argument.
# --------------------------------------------------------------------------
expect "the OCI version label" \
    "$(docker image inspect "$image" --format '{{index .Config.Labels "org.opencontainers.image.version"}}')" \
    "$version"
expect "the image identity" \
    "$(docker image inspect "$image" --format '{{.Config.User}}')" \
    "65532:65532"
expect_empty_map "the published ports" \
    "$(docker image inspect "$image" --format '{{json .Config.ExposedPorts}}')"
expect "the healthcheck" \
    "$(docker image inspect "$image" --format '{{json .Config.Healthcheck}}')" \
    "null"

if output=$(docker run --rm --pull=never "$image" --version 2>&1); then
    fail "the entrypoint accepted the --version argument"
fi
case "$output" in
    *"takes no arguments"*) ;;
    *) fail "unexpected refusal for an argument: $output" ;;
esac

# --------------------------------------------------------------------------
# 2. The declared profile of the container that runs the server.
# --------------------------------------------------------------------------
fixture=$(mktemp -d "${TMPDIR:-/tmp}/notes-release-smoke.XXXXXX")
container=""
cleanup() {
    if [ -n "$container" ]; then
        docker rm -f "$container" >/dev/null 2>&1 || true
    fi
    # The vault belongs to the container identity: hand it back to the
    # operator so the tree can be removed.
    docker run --rm --pull=never --user=0:0 --read-only \
        --mount "type=bind,src=$fixture,dst=/work" --entrypoint sh "$image" \
        -c "chown -R $(id -u):$(id -g) /work && chmod -R u+rwx /work" >/dev/null 2>&1 || true
    rm -rf "$fixture"
}
trap cleanup EXIT

container=$(docker create --pull=never -i --init --network=none \
    --user=65532:65532 --read-only \
    --tmpfs /tmp:size=64m,mode=1777,noexec,nosuid,nodev \
    --cap-drop=ALL --security-opt=no-new-privileges:true \
    --mount "type=bind,src=$fixture,dst=/vault" "$image")

expect "the network mode" \
    "$(docker inspect "$container" --format '{{.HostConfig.NetworkMode}}')" "none"
expect "the read-only root" \
    "$(docker inspect "$container" --format '{{.HostConfig.ReadonlyRootfs}}')" "true"
expect "the dropped capabilities" \
    "$(docker inspect "$container" --format '{{json .HostConfig.CapDrop}}')" '["ALL"]'
expect "the privilege guard" \
    "$(docker inspect "$container" --format '{{json .HostConfig.SecurityOpt}}')" \
    '["no-new-privileges:true"]'
expect "the temporary filesystem" \
    "$(docker inspect "$container" --format '{{json .HostConfig.Tmpfs}}')" \
    '{"/tmp":"size=64m,mode=1777,noexec,nosuid,nodev"}'
expect "the runtime init" \
    "$(docker inspect "$container" --format '{{.HostConfig.Init}}')" "true"
expect "the open stdin" \
    "$(docker inspect "$container" --format '{{.Config.OpenStdin}}')" "true"
expect "the terminal" \
    "$(docker inspect "$container" --format '{{.Config.Tty}}')" "false"
expect_empty_map "the published ports" \
    "$(docker inspect "$container" --format '{{json .HostConfig.PortBindings}}')"
expect "the writable mounts" \
    "$(docker inspect "$container" --format '{{range .Mounts}}{{.Destination}}:{{.RW}} {{end}}')" \
    "/vault:true "
docker rm "$container" >/dev/null
container=""

# --------------------------------------------------------------------------
# 3. The disposable bind, owned by the container identity.
# --------------------------------------------------------------------------
docker run --rm --pull=never --user=0:0 --read-only \
    --mount "type=bind,src=$fixture,dst=/work" --entrypoint chown "$image" \
    65532:65532 /work >/dev/null
printf 'docker-release-smoke: image=%s id=%s\n' \
    "$image" "$(docker image inspect "$image" --format '{{.Id}}')"
printf 'docker-release-smoke: fixture=%s owner=%s\n' \
    "$fixture" "$(stat -c '%u:%g' "$fixture")"

# --------------------------------------------------------------------------
# 4. The public contract over MCP stdio, the effective profile of the
#    running container and the persistence across a recreation.
# --------------------------------------------------------------------------
python3 scripts/notes_container.py protocol \
    --image "$image" --fixture "$fixture" --version "$version"
python3 scripts/notes_container.py controls --image "$image"

printf 'docker-release-smoke: passed for %s (version %s)\n' "$image" "$version"
