"""Drive the Notes container over MCP stdio with the Python standard library.

The release smoke (`scripts/docker-release-smoke.sh`) and the profile probe
(`scripts/docker-profile-probe.sh`) share the same container recipe and the
same minimal JSON-RPC client. Both run on a bare Python 3 install: the
shared publish job has no MCP SDK, so the probe speaks the protocol directly.

The module is a library plus a small CLI:

    notes_container.py protocol  --image IMAGE --fixture DIR --version V
    notes_container.py lifecycle --image IMAGE --fixture DIR
    notes_container.py controls  --image IMAGE

Every subcommand prints a JSON report on stdout and exits non-zero when an
assertion fails. Diagnostics go to stderr.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

VAULT_UID = 65532
VAULT_GID = 65532
VAULT_TARGET = "/vault"
TMPFS_SPEC = "/tmp:size=64m,mode=1777,noexec,nosuid,nodev"
PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "Percival Notes MCP"
STATUS_TEMPLATE = "Percival Notes MCP Server operational. Version: {version}. Root: vault"
ENVELOPE_START = "<<<BEGIN_UNTRUSTED_NOTE_CONTENT>>>"
ENVELOPE_END = "<<<END_UNTRUSTED_NOTE_CONTENT>>>"
GUIDE_URI = "notes://guide/okf-v0.2"
DEFAULT_TIMEOUT = 90.0

# The public tool surface. A change here is a breaking change for the
# consumers of the server and must be coordinated before the version moves.
EXPECTED_TOOLS: dict[str, tuple[dict[str, set[str]], list[str]]] = {
    "notes_read": ({"path": {"string"}}, ["path"]),
    "notes_write": (
        {
            "path": {"string"},
            "yaml_frontmatter": {"string"},
            "markdown_content": {"string"},
        },
        ["path", "yaml_frontmatter", "markdown_content"],
    ),
    "notes_glob": ({"pattern": {"string"}}, ["pattern"]),
    "notes_mkdir": ({"path": {"string"}}, ["path"]),
    "notes_rm": ({"path": {"string"}}, ["path"]),
    "notes_rmdir": ({"path": {"string"}}, ["path"]),
    "notes_search": (
        {"query": {"string", "array"}, "path": {"string"}, "in_markdown": {"boolean"}},
        ["query"],
    ),
    "notes_list_tags": ({}, []),
    "notes_get_backlinks": ({"path": {"string"}}, ["path"]),
    "notes_read_multiple": ({"paths": {"array"}}, ["paths"]),
    "notes_get_stats": ({}, []),
    "notes_get_status": ({}, []),
}

# The container image ships no credential; the runtime adds only these.
# LC_CTYPE comes from the runtime, not from the image.
EXPECTED_ENVIRONMENT = {
    "HOME",
    "HOSTNAME",
    "LC_CTYPE",
    "PATH",
    "PYTHONDONTWRITEBYTECODE",
    "PYTHONUNBUFFERED",
}

CONTROL_SCRIPT = r"""
import json, os


def mounts():
    entries = []
    with open("/proc/mounts", encoding="utf-8") as handle:
        for line in handle:
            parts = line.split()
            entries.append(
                {
                    "target": parts[1],
                    "fstype": parts[2],
                    "options": parts[3].split(","),
                }
            )
    return entries


status = {}
with open("/proc/self/status", encoding="utf-8") as handle:
    for line in handle:
        key, _, value = line.partition(":")
        if key in {"CapEff", "CapBnd", "NoNewPrivs", "Uid", "Gid"}:
            status[key] = value.strip()

interfaces = []
with open("/proc/net/dev", encoding="utf-8") as handle:
    for line in handle.read().splitlines()[2:]:
        name = line.split(":")[0].strip()
        if name:
            interfaces.append(name)

print(
    json.dumps(
        {
            "uid": os.getuid(),
            "gid": os.getgid(),
            "pid1": open("/proc/1/comm", encoding="utf-8").read().strip(),
            "stdin_isatty": os.isatty(0),
            "stdout_isatty": os.isatty(1),
            "stderr_isatty": os.isatty(2),
            "status": status,
            "mounts": mounts(),
            "interfaces": interfaces,
            "env": sorted(os.environ),
            "root_writable": os.access("/", os.W_OK),
        }
    )
)
"""

PLANT_SCRIPT = r"""
import os, sys

path = sys.argv[1]
body = sys.argv[2].encode("utf-8")
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "wb") as handle:
    handle.write(body)
os.chmod(path, 0o600)
"""


NOTE_INSPECTION_SCRIPT = r"""
import hashlib, os, stat, sys

path = sys.argv[1]
info = os.stat(path)
with open(path, "rb") as handle:
    raw = handle.read()
print(
    "%d %d %o %d %s %d"
    % (
        info.st_uid,
        info.st_gid,
        stat.S_IMODE(info.st_mode),
        len(raw),
        hashlib.sha256(raw).hexdigest(),
        info.st_mtime_ns,
    )
)
sys.stdout.write(raw.decode("utf-8", errors="replace"))
"""


class ProbeError(RuntimeError):
    """An assertion of the release smoke or of the profile probe failed."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise ProbeError(message)


def direct_command(
    image: str,
    fixture: str | None = None,
    *,
    extra: list[str] | None = None,
    env: list[str] | None = None,
    network: str = "none",
    tmpfs: str = TMPFS_SPEC,
    detach: bool = False,
    remove: bool = True,
) -> list[str]:
    """Build the direct recipe: stdio only, one init, no network, read-only root."""
    command = ["docker", "run", "--pull=never"]
    if detach:
        command.append("-d")
    elif remove:
        command.append("--rm")
    command += [
        "-i",
        "--init",
        f"--network={network}",
        f"--user={VAULT_UID}:{VAULT_GID}",
        "--read-only",
        "--tmpfs",
        tmpfs,
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
    ]
    if fixture is not None:
        command += ["--mount", f"type=bind,src={fixture},dst={VAULT_TARGET}"]
    for item in env or []:
        command += ["--env", item]
    command += list(extra or [])
    command.append(image)
    return command


def chown_fixture(image: str, path: Path, uid: int, gid: int) -> None:
    """Change the ownership of a fixture tree.

    The host operator does not own the container identity, so the ownership is
    applied by a root helper container: the Docker daemon is root, and no
    `sudo` password is needed on the runner.
    """
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--user=0:0",
            "--read-only",
            "--mount",
            f"type=bind,src={path},dst=/work",
            "--entrypoint",
            "chown",
            image,
            f"{uid}:{gid}",
            "/work",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )


def prepare_fixture(image: str, path: Path) -> None:
    """Give the disposable bind to the container identity."""
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o755)
    chown_fixture(image, path, VAULT_UID, VAULT_GID)


def release_fixture(image: str, path: Path) -> None:
    """Hand the fixture back to the operator so it can be removed."""
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--user=0:0",
            "--read-only",
            "--mount",
            f"type=bind,src={path},dst=/work",
            "--entrypoint",
            "sh",
            image,
            "-c",
            f"chown -R {os.getuid()}:{os.getgid()} /work && chmod -R u+rwx /work",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )


class McpSession:
    """A minimal MCP stdio client: newline-delimited JSON-RPC over pipes."""

    def __init__(
        self,
        command: list[str],
        timeout: float = DEFAULT_TIMEOUT,
        process: subprocess.Popen[str] | None = None,
    ) -> None:
        self.command = command
        self.timeout = timeout
        self.stderr_lines: list[str] = []
        self.server_info: dict[str, object] = {}
        self._process: subprocess.Popen[str] | None = process
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._next_id = 0

    # -- process lifecycle -------------------------------------------------
    def _drain_stderr(self) -> None:
        assert self._process is not None and self._process.stderr is not None
        for line in self._process.stderr:
            self.stderr_lines.append(line.rstrip("\n"))

    def _drain_stdout(self) -> None:
        assert self._process is not None and self._process.stdout is not None
        for line in self._process.stdout:
            self._queue.put(line)
        self._queue.put(None)

    def __enter__(self) -> "McpSession":
        if self._process is None:
            self._process = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        threading.Thread(target=self._drain_stderr, daemon=True).start()
        threading.Thread(target=self._drain_stdout, daemon=True).start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> int | None:
        if self._process is None:
            return None
        if self._process.poll() is None:
            try:
                assert self._process.stdin is not None
                self._process.stdin.close()
            except OSError:
                pass
            try:
                self._process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
        return self._process.returncode

    @property
    def returncode(self) -> int | None:
        return self._process.returncode if self._process else None

    # -- protocol ----------------------------------------------------------
    def send(self, payload: dict[str, object]) -> int:
        assert self._process is not None and self._process.stdin is not None
        self._next_id += 1
        message = {"jsonrpc": "2.0", "id": self._next_id, **payload}
        self._process.stdin.write(json.dumps(message) + "\n")
        self._process.stdin.flush()
        return self._next_id

    def notify(self, method: str, params: dict[str, object] | None = None) -> None:
        assert self._process is not None and self._process.stdin is not None
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        self._process.stdin.write(json.dumps(message) + "\n")
        self._process.stdin.flush()

    def request(
        self, method: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> dict[str, object]:
        request_id = self.send({"method": method, "params": params or {}})
        return self.await_response(request_id, timeout)

    def await_response(self, request_id: int, timeout: float | None = None) -> dict[str, object]:
        deadline = time.monotonic() + (timeout or self.timeout)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProbeError(f"timed out waiting for the response to request {request_id}")
            try:
                line = self._queue.get(timeout=remaining)
            except queue.Empty:
                raise ProbeError(f"timed out waiting for the response to request {request_id}")
            if line is None:
                raise ProbeError(
                    f"the server closed stdout before answering request {request_id}; "
                    f"stderr: {' | '.join(self.stderr_lines[-5:])}"
                )
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                raise ProbeError(f"stdout carries a line that is not JSON-RPC: {line[:200]!r}")
            if message.get("id") != request_id:
                continue
            if "error" in message:
                raise ProbeError(f"request {request_id} failed: {message['error']}")
            result = message.get("result")
            if not isinstance(result, dict):
                raise ProbeError(f"request {request_id} returned no result object")
            return result

    def initialize(self) -> dict[str, object]:
        result = self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "percival-release-smoke", "version": "1"},
            },
        )
        info = result.get("serverInfo")
        require(isinstance(info, dict), "initialize returned no serverInfo")
        self.server_info = info
        self.notify("notifications/initialized")
        return result

    def call_tool(self, name: str, arguments: dict[str, object] | None = None) -> object:
        result = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        require(not result.get("isError"), f"tool {name} reported an error: {result}")
        structured = result.get("structuredContent")
        if isinstance(structured, dict) and "result" in structured:
            return structured["result"]
        content = result.get("content")
        require(
            isinstance(content, list) and content and isinstance(content[0], dict),
            f"tool {name} returned no content",
        )
        text = str(content[0].get("text", ""))
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text


def schema_kinds(schema: dict[str, object]) -> set[str]:
    """Reduce a JSON-schema property to the set of declared kinds."""
    if "anyOf" in schema:
        kinds: set[str] = set()
        for option in schema.get("anyOf") or []:
            if isinstance(option, dict):
                kinds |= schema_kinds(option)
        return kinds
    kind = schema.get("type")
    if isinstance(kind, str):
        return {kind}
    if isinstance(kind, list):
        return {item for item in kind if isinstance(item, str)}
    return set()


def check_tool_surface(tools: object) -> dict[str, object]:
    """Check the 12 public tools: names, input properties, types and required."""
    require(isinstance(tools, list), "tools/list returned no tool list")
    listed = {tool.get("name"): tool for tool in tools if isinstance(tool, dict)}
    names = sorted(name for name in listed if isinstance(name, str))
    require(
        names == sorted(EXPECTED_TOOLS),
        f"tools/list exposes {names}, expected {sorted(EXPECTED_TOOLS)}",
    )
    for name, (properties, required) in EXPECTED_TOOLS.items():
        schema = listed[name].get("inputSchema")
        require(isinstance(schema, dict), f"tool {name} has no input schema")
        require(schema.get("type") == "object", f"tool {name} schema is not an object")
        declared = schema.get("properties")
        require(isinstance(declared, dict), f"tool {name} has no schema properties")
        require(
            sorted(declared) == sorted(properties),
            f"tool {name} declares {sorted(declared)}, expected {sorted(properties)}",
        )
        require(
            sorted(schema.get("required") or []) == sorted(required),
            f"tool {name} requires {sorted(schema.get('required') or [])}, expected {sorted(required)}",
        )
        for property_name, kinds in properties.items():
            observed = schema_kinds(declared[property_name])
            require(
                kinds <= observed,
                f"tool {name} property {property_name} declares {observed}, expected {sorted(kinds)}",
            )
    return {"tools": names, "count": len(names)}


def check_resources(resources: object) -> dict[str, object]:
    require(isinstance(resources, list), "resources/list returned no resource list")
    uris = sorted(str(item.get("uri")) for item in resources if isinstance(item, dict))
    require(uris == [GUIDE_URI], f"resources/list exposes {uris}, expected [{GUIDE_URI!r}]")
    mime = [item.get("mimeType") for item in resources if isinstance(item, dict)]
    require(mime == ["text/markdown"], f"the guide resource declares mimeType {mime}")
    return {"resources": uris}


def check_prompts(prompts: object) -> dict[str, object]:
    require(isinstance(prompts, list), "prompts/list returned no prompt list")
    names = sorted(str(item.get("name")) for item in prompts if isinstance(item, dict))
    expected = ["notes_create_concept", "notes_research_and_link"]
    require(names == expected, f"prompts/list exposes {names}, expected {expected}")
    for item in prompts:
        arguments = item.get("arguments") or []
        required = sorted(argument.get("name") for argument in arguments if argument.get("required"))
        if item.get("name") == "notes_create_concept":
            require(
                required == ["topic"],
                f"notes_create_concept requires {required}, expected ['topic']",
            )
        else:
            require(
                required == ["topic"],
                f"notes_research_and_link requires {required}, expected ['topic']",
            )
    return {"prompts": names}


VAULT_LISTING_SCRIPT = r"""
import json, os, stat

entries = []
for name in sorted(os.listdir("/vault")):
    info = os.lstat(os.path.join("/vault", name))
    entries.append(
        {
            "name": name,
            "uid": info.st_uid,
            "gid": info.st_gid,
            "mode": stat.S_IMODE(info.st_mode),
            "size": info.st_size,
            "is_file": stat.S_ISREG(info.st_mode),
        }
    )
print(json.dumps(entries))
"""


def vault_listing(image: str, fixture: str) -> list[dict[str, object]]:
    """List the vault as the container identity: the host may not read it."""
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--network=none",
            f"--user={VAULT_UID}:{VAULT_GID}",
            "--read-only",
            "--mount",
            f"type=bind,src={fixture},dst={VAULT_TARGET}",
            "--entrypoint",
            "python",
            image,
            "-c",
            VAULT_LISTING_SCRIPT,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    require(
        result.returncode == 0,
        f"the container identity could not list the vault: {result.stderr.strip()[-500:]}",
    )
    return json.loads(result.stdout)


def inspect_note(image: str, fixture: str, relative: str) -> dict[str, object]:
    """Read a note from the fixture as the container identity."""
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--network=none",
            f"--user={VAULT_UID}:{VAULT_GID}",
            "--read-only",
            "--mount",
            f"type=bind,src={fixture},dst={VAULT_TARGET}",
            "--entrypoint",
            "python",
            image,
            "-c",
            NOTE_INSPECTION_SCRIPT,
            f"{VAULT_TARGET}/{relative}",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    require(
        result.returncode == 0,
        f"the container identity could not read {relative}: {result.stderr.strip()[-500:]}",
    )
    header, _, body = result.stdout.partition("\n")
    fields = header.split()
    require(len(fields) == 6, f"unexpected inspection header: {header!r}")
    return {
        "uid": int(fields[0]),
        "gid": int(fields[1]),
        "mode": int(fields[2], 8),
        "bytes": int(fields[3]),
        "sha256": fields[4],
        "mtime_ns": int(fields[5]),
        "body": body,
    }


def collect_controls(image: str) -> dict[str, object]:
    """Read the effective container state from inside a container with the recipe."""
    command = direct_command(image, fixture=None, extra=["--entrypoint", "python"])
    command = command[:-1] + [image, "-c", CONTROL_SCRIPT]
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    require(
        result.returncode == 0,
        f"the control probe failed: {result.stderr.strip()[-500:]}",
    )
    return json.loads(result.stdout)


def check_controls(state: dict[str, object]) -> dict[str, object]:
    """Assert the effective profile: identity, init, mounts, network, caps."""
    require(state.get("uid") == VAULT_UID, f"the container runs as uid {state.get('uid')}")
    require(state.get("gid") == VAULT_GID, f"the container runs as gid {state.get('gid')}")
    require(
        state.get("pid1") == "docker-init",
        f"the container PID 1 is {state.get('pid1')!r}, expected the runtime init",
    )
    for stream in ("stdin_isatty", "stdout_isatty", "stderr_isatty"):
        require(state.get(stream) is False, f"{stream} is a terminal")
    status = state.get("status") or {}
    require(
        int(str(status.get("CapEff", "0x0")), 16) == 0,
        f"the container keeps capabilities: {status.get('CapEff')}",
    )
    require(status.get("NoNewPrivs") == "1", f"NoNewPrivs is {status.get('NoNewPrivs')}")
    require(state.get("root_writable") is False, "the root filesystem is writable")
    require(
        state.get("interfaces") == ["lo"],
        f"the container has network interfaces {state.get('interfaces')}",
    )
    environment = set(state.get("env") or [])
    require(
        environment <= EXPECTED_ENVIRONMENT,
        f"the container environment carries unexpected entries: "
        f"{sorted(environment - EXPECTED_ENVIRONMENT)}",
    )
    mounts = {entry["target"]: entry for entry in state.get("mounts") or []}
    root = mounts.get("/")
    require(root is not None, "the root filesystem is not listed in /proc/mounts")
    require("ro" in root["options"], f"the root filesystem is not read-only: {root['options']}")
    temporary = mounts.get("/tmp")
    require(temporary is not None, "/tmp is not a separate mount")
    require(temporary["fstype"] == "tmpfs", f"/tmp is a {temporary['fstype']}, expected tmpfs")
    for option in ("noexec", "nosuid", "nodev"):
        require(option in temporary["options"], f"/tmp is missing {option}: {temporary['options']}")
    require(
        "size=65536k" in temporary["options"],
        f"/tmp is not bounded to 64 MiB: {temporary['options']}",
    )
    vault = mounts.get(VAULT_TARGET)
    require(vault is None, "/vault is not a bind mount in the control probe")
    return {
        "uid": state["uid"],
        "gid": state["gid"],
        "pid1": state["pid1"],
        "capabilities": "none",
        "no_new_privileges": True,
        "root_read_only": True,
        "tmpfs": temporary["options"],
        "interfaces": state["interfaces"],
        "environment": sorted(environment),
    }


def protocol_probe(image: str, fixture: str, version: str) -> dict[str, object]:
    """Exercise the public contract of the image over MCP stdio."""
    report: dict[str, object] = {"image": image, "version": version}
    command = direct_command(image, fixture)
    started = time.monotonic()
    with McpSession(command) as session:
        session.initialize()
        report["startup_seconds"] = round(time.monotonic() - started, 3)
        info = session.server_info
        report["server_name"] = info.get("name")
        report["server_version"] = info.get("version")
        require(
            info.get("name") == SERVER_NAME,
            f"the server announces {info.get('name')!r}, expected {SERVER_NAME!r}",
        )
        require(
            info.get("version") == version,
            f"the server announces version {info.get('version')!r}, expected {version!r}",
        )
        tools = session.request("tools/list")
        report.update(check_tool_surface(tools.get("tools")))
        resources = session.request("resources/list")
        report.update(check_resources(resources.get("resources")))
        guide = session.request("resources/read", {"uri": GUIDE_URI})
        contents = guide.get("contents") or []
        require(bool(contents), "the OKF guide resource carries no content")
        guide_text = str(contents[0].get("text", ""))
        for marker in (ENVELOPE_START, ENVELOPE_END, "in_markdown"):
            require(marker in guide_text, f"the OKF guide does not mention {marker!r}")
        prompts = session.request("prompts/list")
        report.update(check_prompts(prompts.get("prompts")))

        stats = session.call_tool("notes_get_stats")
        require(isinstance(stats, dict), f"notes_get_stats returned {stats!r}")
        require(stats.get("total_notes") == 0, f"the fresh vault is not empty: {stats}")
        require(stats.get("unreadable_files") == 0, f"the fresh vault has unreadable files: {stats}")
        report["stats"] = stats

        status = session.call_tool("notes_get_status")
        require(isinstance(status, str), f"notes_get_status returned {status!r}")
        require(version in status, f"notes_get_status does not report the version: {status!r}")
        require(
            STATUS_TEMPLATE.format(version=version) == status,
            f"notes_get_status changed its wording: {status!r}",
        )

        body = "ReleaseSmokeBody term-release-smoke"
        written = session.call_tool(
            "notes_write",
            {
                "path": "release-smoke.md",
                "yaml_frontmatter": "---\ntype: Reference\ntags: [release-smoke]\n---",
                "markdown_content": f"# Release smoke\n\n{body}\n",
            },
        )
        require(isinstance(written, str) and written, f"notes_write returned {written!r}")
        content = session.call_tool("notes_read", {"path": "release-smoke.md"})
        require(isinstance(content, str), f"notes_read returned {content!r}")
        require("Source: release-smoke.md" in content, "the read carries no source line")
        require(ENVELOPE_START in content, "the read carries no untrusted-data envelope")
        require(ENVELOPE_END in content, "the read carries no untrusted-data envelope end")
        require(body in content, "the read lost the note body")
        report["read_envelope"] = True

        matches = session.call_tool(
            "notes_search", {"query": "term-release-smoke", "in_markdown": True}
        )
        require(
            matches == ["release-smoke.md"],
            f"the literal body search returned {matches!r}, expected ['release-smoke.md']",
        )
        frontmatter_only = session.call_tool("notes_search", {"query": "term-release-smoke"})
        require(
            frontmatter_only == [],
            f"the body term leaked into the frontmatter search: {frontmatter_only!r}",
        )
        report["search"] = matches

        session.close()
        report["exit_code_after_eof"] = session.returncode
        require(
            session.returncode == 0,
            f"the server did not exit cleanly on EOF: {session.returncode}",
        )
    report["stderr_is_diagnostic"] = True
    return report


def protocol_with_persistence(image: str, fixture: str, version: str) -> dict[str, object]:
    """Write, recreate the container with the same bind, and check the note."""
    report = protocol_probe(image, fixture, version)
    note = inspect_note(image, fixture, "release-smoke.md")
    report["note"] = {
        "uid": note["uid"],
        "gid": note["gid"],
        "mode": oct(int(note["mode"])),
        "bytes": note["bytes"],
    }
    require(note["uid"] == VAULT_UID, f"the note is owned by uid {note['uid']}")
    require(note["gid"] == VAULT_GID, f"the note is owned by gid {note['gid']}")
    require(int(note["mode"]) == 0o600, f"the note mode is {oct(int(note['mode']))}, expected 0o600")
    require("term-release-smoke" in str(note["body"]), "the note body did not survive")

    command = direct_command(image, fixture)
    with McpSession(command) as session:
        session.initialize()
        content = session.call_tool("notes_read", {"path": "release-smoke.md"})
        require(
            isinstance(content, str) and "term-release-smoke" in content,
            "the recreated container did not read the persisted note",
        )
        session.close()
        require(session.returncode == 0, "the recreated container did not exit cleanly")
    report["recreated"] = True
    return report


def wait_for_exit(container: str, timeout: float = 30.0) -> dict[str, object] | None:
    """Wait for a container to stop and read its exit state, or None on timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = json.loads(
            subprocess.run(
                ["docker", "inspect", container, "--format", "{{json .State}}"],
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            ).stdout
        )
        if not state.get("Running"):
            return state
        time.sleep(0.05)
    return None


def plant_file(image: str, fixture: str, relative: str, body: str) -> None:
    """Write a file into the vault as the container identity.

    Legacy notes predate the OKF cutover: they are planted directly, never
    through `notes_write`, which refuses a concept without a type.
    """
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--network=none",
            f"--user={VAULT_UID}:{VAULT_GID}",
            "--read-only",
            "--mount",
            f"type=bind,src={fixture},dst={VAULT_TARGET}",
            "--entrypoint",
            "python",
            image,
            "-c",
            PLANT_SCRIPT,
            f"{VAULT_TARGET}/{relative}",
            body,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    require(
        result.returncode == 0,
        f"could not plant {relative} in the vault: {result.stderr.strip()[-500:]}",
    )


def call_tool_error(session: McpSession, name: str, arguments: dict[str, object]) -> str:
    """Call a tool that must fail and return the reported error."""
    result = session.request("tools/call", {"name": name, "arguments": arguments})
    require(result.get("isError"), f"the tool {name} accepted an invalid request")
    content = result.get("content")
    require(
        isinstance(content, list) and content and isinstance(content[0], dict),
        f"the refused call {name} returned no message",
    )
    return str(content[0].get("text", ""))


def data_probe(image_a: str, image_b: str, fixture: str) -> dict[str, object]:
    """Check the format rules and the vault across two identified images.

    The legacy note is planted before the first read: the server must return
    it unchanged, without a rewrite.
    """
    report: dict[str, object] = {"image_a": image_a, "image_b": image_b}
    legacy = "---\ntitle: Legacy concept\ntags: [legacy]\n---\n# Legacy\nLegacy body without a type.\n"
    plant_file(image_a, fixture, "legacy.md", legacy)
    before = inspect_note(image_a, fixture, "legacy.md")
    report["legacy"] = {
        "sha256": before["sha256"],
        "mode": oct(int(before["mode"])),
        "uid": before["uid"],
    }

    with McpSession(direct_command(image_a, fixture)) as session:
        session.initialize()
        content = session.call_tool("notes_read", {"path": "legacy.md"})
        require(isinstance(content, str), f"notes_read returned {content!r}")
        require("Legacy body without a type." in content, "the legacy body was not returned")
        require(ENVELOPE_START in content, "the legacy read carries no envelope")
        require("title: Legacy concept" in content, "the legacy frontmatter was not returned")

        # A concept requires a type; the refusal must not create the file.
        error = call_tool_error(
            session,
            "notes_write",
            {
                "path": "no-type.md",
                "yaml_frontmatter": "---\ntags: [invalid]\n---",
                "markdown_content": "body",
            },
        )
        require("type" in error, f"the refusal does not mention the type: {error!r}")
        names = {str(entry["name"]) for entry in vault_listing(image_a, fixture)}
        require("no-type.md" not in names, "the refused write created a note")
        report["type_is_mandatory"] = True

        # The reserved documents keep their own rules.
        reserved_error = call_tool_error(
            session,
            "notes_write",
            {
                "path": "log.md",
                "yaml_frontmatter": "---\ntype: Reference\n---",
                "markdown_content": "history",
            },
        )
        require(
            "Reserved document" in reserved_error,
            f"the reserved document refusal is unexpected: {reserved_error!r}",
        )
        call_tool_error(
            session,
            "notes_write",
            {
                "path": "index.md",
                "yaml_frontmatter": "---\ntype: Reference\n---",
                "markdown_content": "listing",
            },
        )
        session.call_tool(
            "notes_write",
            {
                "path": "index.md",
                "yaml_frontmatter": '---\nokf_version: "0.2"\n---',
                "markdown_content": "# Index\n",
            },
        )
        session.call_tool(
            "notes_write",
            {"path": "log.md", "yaml_frontmatter": "", "markdown_content": "history\n"},
        )
        report["reserved_documents"] = True

        # A first note, written by the image A.
        session.call_tool(
            "notes_write",
            {
                "path": "from-a.md",
                "yaml_frontmatter": "---\ntype: Reference\ntags: [round-trip]\n---",
                "markdown_content": "Written by image A.\n",
            },
        )
        session.close()
        require(session.returncode == 0, "the server did not exit cleanly on EOF")

    after = inspect_note(image_a, fixture, "legacy.md")
    require(
        after["sha256"] == before["sha256"],
        "the legacy note was rewritten by the read",
    )
    require(
        after["mtime_ns"] == before["mtime_ns"],
        "the legacy note was touched by the read",
    )
    report["legacy_unchanged"] = True

    # A -> B -> A: one process at a time, the same bind, two identified images.
    with McpSession(direct_command(image_b, fixture)) as session:
        session.initialize()
        content = session.call_tool("notes_read", {"path": "from-a.md"})
        require(
            isinstance(content, str) and "Written by image A." in content,
            "the image B did not read the note written by the image A",
        )
        session.call_tool(
            "notes_write",
            {
                "path": "from-b.md",
                "yaml_frontmatter": "---\ntype: Reference\ntags: [round-trip]\n---",
                "markdown_content": "Written by image B.\n",
            },
        )
        session.close()
        require(session.returncode == 0, "the image B did not exit cleanly on EOF")

    with McpSession(direct_command(image_a, fixture)) as session:
        session.initialize()
        content = session.call_tool("notes_read", {"path": "from-b.md"})
        require(
            isinstance(content, str) and "Written by image B." in content,
            "the image A did not read the note written by the image B",
        )
        legacy_content = session.call_tool("notes_read", {"path": "legacy.md"})
        require(
            isinstance(legacy_content, str) and "Legacy body without a type." in legacy_content,
            "the legacy note did not survive the round trip",
        )
        session.close()
        require(session.returncode == 0, "the image A did not exit cleanly on EOF")
    report["round_trip"] = ["A", "B", "A"]
    return report


def vault_check(image: str, fixture: str) -> dict[str, object]:
    """Read every note of a vault and write one: the server identity works."""
    with McpSession(direct_command(image, fixture)) as session:
        session.initialize()
        stats = session.call_tool("notes_get_stats")
        entries = vault_listing(image, fixture)
        notes = sorted(
            str(entry["name"]) for entry in entries if str(entry["name"]).endswith(".md")
        )
        for name in notes:
            content = session.call_tool("notes_read", {"path": name})
            require(isinstance(content, str), f"the note {name} was not readable")
        session.call_tool(
            "notes_write",
            {
                "path": "restore-probe.md",
                "yaml_frontmatter": "---\ntype: Reference\n---",
                "markdown_content": "written after the restore",
            },
        )
        probe = session.call_tool("notes_read", {"path": "restore-probe.md"})
        require(
            isinstance(probe, str) and "written after the restore" in probe,
            "the restored vault refused the write of the server identity",
        )
        session.call_tool("notes_rm", {"path": "restore-probe.md"})
        session.close()
        require(session.returncode == 0, "the server did not exit cleanly on EOF")
    return {"notes": notes, "stats": stats, "write_probe": "ok"}


def lifecycle_probe(image: str, fixture: str) -> dict[str, object]:
    """Measure startup, EOF, SIGTERM and SIGINT, at rest and mid-operation."""
    report: dict[str, object] = {"image": image}
    command = direct_command(image, fixture)

    # Startup and EOF, in one attached process.
    started = time.monotonic()
    with McpSession(command) as session:
        session.initialize()
        startup = time.monotonic() - started
        report["startup_seconds"] = round(startup, 3)
        assert session._process is not None and session._process.stdin is not None
        session._process.stdin.close()
        eof_started = time.monotonic()
        session._process.wait(timeout=30)
        report["eof_seconds"] = round(time.monotonic() - eof_started, 3)
        report["eof_exit_code"] = session._process.returncode
        require(
            session._process.returncode == 0,
            f"the server did not exit cleanly on EOF: {session._process.returncode}",
        )

    # SIGTERM and SIGINT at rest, and with an operation in progress.
    for signal_name in ("SIGTERM", "SIGINT"):
        report[signal_name.lower()] = _signal_case(image, fixture, signal_name)
    report["interrupted_write"] = _interrupted_write(image, fixture)
    return report


def create_container(image: str, fixture: str, name: str) -> str:
    """Create a container with the direct recipe and return its identifier."""
    result = subprocess.run(
        [
            "docker",
            "create",
            "--pull=never",
            "-i",
            "--init",
            "--network=none",
            f"--user={VAULT_UID}:{VAULT_GID}",
            "--read-only",
            "--tmpfs",
            TMPFS_SPEC,
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--mount",
            f"type=bind,src={fixture},dst={VAULT_TARGET}",
            "--name",
            name,
            image,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    require(
        result.returncode == 0,
        f"could not create the container {name}: {result.stderr.strip()[-500:]}",
    )
    return result.stdout.strip()


def attach_container(container: str) -> McpSession:
    """Attach to a created container with the stdio pipes of the client."""
    attach = subprocess.Popen(
        ["docker", "start", "-ai", container],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    return McpSession([], process=attach)


def _signal_case(
    image: str, fixture: str, signal_name: str, window: float = 10.0
) -> dict[str, object]:
    """Stop an attached container with a signal and record the exit semantics.

    A signal that does not stop the server is escalated with SIGTERM: the
    manager that owns the container needs the deadline, not the surprise.
    """
    name = f"notes-profile-{signal_name.lower()}-{os.getpid()}"
    container = create_container(image, fixture, name)
    try:
        with attach_container(container) as session:
            session.initialize()
            signal_started = time.monotonic()
            subprocess.run(
                ["docker", "kill", "--signal", signal_name, container],
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            state = wait_for_exit(container, timeout=window)
            result: dict[str, object] = {
                "signal": signal_name,
                "seconds": round(time.monotonic() - signal_started, 3),
                "stopped": state is not None,
            }
            if state is None:
                # The server survived the signal. Probe it and escalate.
                try:
                    session.call_tool("notes_get_status")
                    result["still_answering"] = True
                except ProbeError:
                    result["still_answering"] = False
                escalation_started = time.monotonic()
                subprocess.run(
                    ["docker", "kill", "--signal", "SIGTERM", container],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                state = wait_for_exit(container, timeout=window)
                result["escalation"] = "SIGTERM"
                result["escalation_seconds"] = round(
                    time.monotonic() - escalation_started, 3
                )
                result["stopped_after_escalation"] = state is not None
            result["exit_code"] = state.get("ExitCode") if state else None
            result["oom_killed"] = state.get("OOMKilled") if state else None
            result["error"] = (state.get("Error") or "") if state else ""
            try:
                session._process.wait(timeout=30)  # type: ignore[union-attr]
            except subprocess.TimeoutExpired:
                session._process.kill()  # type: ignore[union-attr]
                session._process.wait()  # type: ignore[union-attr]
        return result
    finally:
        subprocess.run(
            ["docker", "rm", container], check=False, capture_output=True, text=True, timeout=60
        )


def _interrupted_write(image: str, fixture: str) -> dict[str, object]:
    """Interrupt a write in progress and record the state of the note."""
    name = f"notes-profile-interrupt-{os.getpid()}"
    container = create_container(image, fixture, name)
    try:
        with attach_container(container) as session:
            session.initialize()
            payload = "interrupt-payload-" + ("x" * 900_000)
            request_id = 0
            session.call_tool(
                "notes_write",
                {
                    "path": "anchor.md",
                    "yaml_frontmatter": "---\ntype: Reference\n---",
                    "markdown_content": "anchor",
                },
            )
            # Queue a burst of large writes and signal while they are in
            # flight: a single small write finishes before the signal lands.
            for _ in range(50):
                session.send(
                    {
                        "method": "tools/call",
                        "params": {
                            "name": "notes_write",
                            "arguments": {
                                "path": "interrupted.md",
                                "yaml_frontmatter": "---\ntype: Reference\n---",
                                "markdown_content": payload,
                            },
                        },
                    }
                )
            subprocess.run(
                ["docker", "kill", "--signal", "SIGTERM", container],
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            try:
                session.await_response(request_id, timeout=30)
                completed = True
            except ProbeError:
                completed = False
            state = wait_for_exit(container, timeout=15.0)
            if state is None:
                subprocess.run(
                    ["docker", "kill", "--signal", "SIGKILL", container],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                state = wait_for_exit(container, timeout=15.0)
            try:
                session._process.wait(timeout=30)  # type: ignore[union-attr]
            except subprocess.TimeoutExpired:
                session._process.kill()  # type: ignore[union-attr]
                session._process.wait()  # type: ignore[union-attr]
    finally:
        subprocess.run(
            ["docker", "rm", container], check=False, capture_output=True, text=True, timeout=60
        )

    listing = vault_listing(image, fixture)
    names = {str(entry["name"]) for entry in listing}
    residue = sorted(name for name in names if name.startswith(".notes-"))
    state_of_note = "absent"
    note_bytes = 0
    if "interrupted.md" in names:
        note = inspect_note(image, fixture, "interrupted.md")
        note_bytes = int(note["bytes"])
        state_of_note = "complete" if payload in str(note["body"]) else "partial"
        require(
            state_of_note == "complete",
            "the interrupted write left a partial note on the vault",
        )
    require("anchor.md" in names, "the interrupted write damaged the neighbouring note")
    return {
        "write_completed_before_the_signal": completed,
        "note_state": state_of_note,
        "note_bytes": note_bytes,
        "residue": residue,
        "exit_code": state.get("ExitCode") if state else None,
        "anchor_intact": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    protocol = subparsers.add_parser("protocol", help="exercise the public MCP contract")
    protocol.add_argument("--image", required=True)
    protocol.add_argument("--fixture", required=True)
    protocol.add_argument("--version", required=True)

    lifecycle = subparsers.add_parser("lifecycle", help="measure the container lifecycle")
    lifecycle.add_argument("--image", required=True)
    lifecycle.add_argument("--fixture", required=True)

    data = subparsers.add_parser("data", help="check the format rules and the vault round trip")
    data.add_argument("--image-a", required=True)
    data.add_argument("--image-b", required=True)
    data.add_argument("--fixture", required=True)

    controls = subparsers.add_parser("controls", help="read the effective container profile")
    controls.add_argument("--image", required=True)

    vault = subparsers.add_parser("vault-check", help="read and write a vault as the server")
    vault.add_argument("--image", required=True)
    vault.add_argument("--fixture", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "protocol":
            report = protocol_with_persistence(args.image, args.fixture, args.version)
        elif args.command == "lifecycle":
            report = lifecycle_probe(args.image, args.fixture)
        elif args.command == "data":
            report = data_probe(args.image_a, args.image_b, args.fixture)
        elif args.command == "vault-check":
            report = vault_check(args.image, args.fixture)
        else:
            report = check_controls(collect_controls(args.image))
    except ProbeError as error:
        print(f"notes-container: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(
            f"notes-container: command failed: {' '.join(error.cmd)}: "
            f"{(error.stderr or '')[-500:]}",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
