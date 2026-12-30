#!/usr/bin/env bash
# Rehearse the vault of the Notes image: the format rules, the backup and
# the restore, and the round trip across two identified images.
#
#     bash scripts/docker-vault-rehearsal.sh IMAGE_A IMAGE_B
#
# The vault is synthetic and disposable. The backup keeps its retention in
# an exclusive directory of this rehearsal, and the restore lands in a
# separate empty directory, so the procedure is never exercised against a
# live vault.
set -euo pipefail

image_a=${1:?usage: docker-vault-rehearsal.sh IMAGE_A IMAGE_B}
image_b=${2:?usage: docker-vault-rehearsal.sh IMAGE_A IMAGE_B}

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_root"

fail() {
    printf 'docker-vault-rehearsal: %s\n' "$1" >&2
    exit 1
}

command -v docker >/dev/null || fail "docker is required"
command -v python3 >/dev/null || fail "python3 is required"
docker image inspect "$image_a" >/dev/null 2>&1 || fail "the image $image_a is not available locally"
docker image inspect "$image_b" >/dev/null 2>&1 || fail "the image $image_b is not available locally"

work=$(mktemp -d "${TMPDIR:-/tmp}/notes-vault-rehearsal.XXXXXX")
# The container identity must traverse the mount point to reach the vault.
chmod 0755 "$work"
cleanup() {
    docker run --rm --pull=never --user=0:0 --read-only \
        --mount "type=bind,src=$work,dst=/work" --entrypoint sh "$image_a" \
        -c "chown -R $(id -u):$(id -g) /work && chmod -R u+rwx /work" >/dev/null 2>&1 || true
    rm -rf "$work"
}
trap cleanup EXIT

vault="$work/vault"
mkdir -p "$vault"
docker run --rm --pull=never --user=0:0 --read-only \
    --mount "type=bind,src=$work,dst=/work" --entrypoint chown "$image_a" \
    65532:65532 /work/vault >/dev/null
printf 'docker-vault-rehearsal: image_a=%s id_a=%s\n' \
    "$image_a" "$(docker image inspect "$image_a" --format '{{.Id}}')"
printf 'docker-vault-rehearsal: image_b=%s id_b=%s\n' \
    "$image_b" "$(docker image inspect "$image_b" --format '{{.Id}}')"
printf 'docker-vault-rehearsal: vault=%s owner=%s\n' "$vault" "$(stat -c '%u:%g' "$vault")"

# --------------------------------------------------------------------------
# 1. The format rules and the round trip across the two images.
# --------------------------------------------------------------------------
python3 scripts/notes_container.py data \
    --image-a "$image_a" --image-b "$image_b" --fixture "$vault"

# --------------------------------------------------------------------------
# 2. The backup and the restore, run as root: the owner-only steps need it
#    to read the notes and to reproduce the numeric owner.
# --------------------------------------------------------------------------
docker run --rm --pull=never --user=0:0 --network=none \
    --mount "type=bind,src=$repo_root,dst=/repo,readonly" \
    --mount "type=bind,src=$work,dst=/work" \
    --entrypoint bash "$image_a" -c '
        set -euo pipefail
        /repo/scripts/vault-backup.sh \
            --vault /work/vault --dest /work/backups --label rehearsal
        archive=$(ls -1 /work/backups/*.tar)
        echo "ARCHIVE=$archive"
        echo "ARCHIVE_SHA=$(sha256sum "$archive" | cut -d" " -f1)"
        echo "MANIFEST_OWNER=$(awk -F"\t" "NR > 1 { print \$2 \":\" \$3 }" "$archive.manifest" | sort -u | tr "\n" " ")"
        echo "MANIFEST_MODE=$(awk -F"\t" "NR > 1 { print \$4 }" "$archive.manifest" | sort -u | tr "\n" " ")"
        /repo/scripts/vault-restore.sh --archive "$archive" --target /work/restored
        echo "RESTORED_UID=$(stat -c "%u" /work/restored/vault/legacy.md)"
        echo "RESTORED_GID=$(stat -c "%g" /work/restored/vault/legacy.md)"
        echo "RESTORED_MODE=$(stat -c "%a" /work/restored/vault/legacy.md)"
        echo "RESTORED_SHA=$(sha256sum /work/restored/vault/legacy.md | cut -d" " -f1)"
        echo "ORIGINAL_SHA=$(sha256sum /work/vault/legacy.md | cut -d" " -f1)"
    '

# --------------------------------------------------------------------------
# 3. The restored vault is usable by the server identity.
# --------------------------------------------------------------------------
python3 scripts/notes_container.py vault-check --image "$image_a" --fixture "$work/restored/vault"

printf 'docker-vault-rehearsal: passed for %s and %s\n' "$image_a" "$image_b"
