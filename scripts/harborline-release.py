#!/usr/bin/env python3
"""Build, verify and explicitly publish independently pinned Harborline panel bundles."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPO = "brentpabst/brilliant-ha-kiosk"
IMAGE = (
    "docker.io/library/debian@sha256:"
    "7378260c0a098d27ac206225db5e7d92b8c7c84ea7afccc86eeb513756bbd392"
)
# Each future version needs review of both its source and the integration's independent byte pin.
SOURCES = {
    "v1.7.7-harborline.1": "f1d561f62bd13bcffb22255a479f108f7ed654b3",
    "v1.7.8-harborline.1": "15c920e0341718f6f68618064393ab33b35621f8",
    "v1.7.8-harborline.2": "34b7349d6d29740798c34710007ee2ef539c1ffd",
    "v1.7.8-harborline.3": "2e33731ae15337bafbc930b4462e53e3ed24ae15",
    "v1.7.8-harborline.4": "f29706c28cdda5dd43c7a01cd1ba2ddda4cfeb06",
    "v1.7.8-harborline.5": "0ff218ff0b347da56239833f8e3fc32611a9e565",
}


class Refused(RuntimeError):
    """A release must not proceed."""


@dataclass(frozen=True)
class Plan:
    tag: str
    source: str
    sha256: str
    size: int

    @property
    def name(self) -> str:
        return f"brilliant-ha-kiosk-{self.tag}"

    @property
    def assets(self) -> tuple[str, str, str]:
        return (self.name + ".tar.gz", self.name + ".tar.gz.sha256", self.name + ".release.json")


def reviewed_plan(tag: str) -> Plan:
    """Read the existing literal integration pin without importing HA or evaluating source code."""
    if tag not in SOURCES:
        raise Refused(f"Unknown, unreviewed Harborline tag: {tag}")
    source = SOURCES[tag]
    tree = ast.parse((ROOT / "custom_components/brilliant_kiosk/harborline.py").read_text())
    matches = [
        node.value
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "HARBORLINE_RELEASES"
    ]
    if len(matches) != 1 or not isinstance(matches[0], ast.Dict):
        raise Refused("Expected one literal reviewed integration pin table")
    table = matches[0]
    pins = [
        value
        for key, value in zip(table.keys, table.values, strict=True)
        if isinstance(key, ast.Constant) and key.value == tag
    ]
    if len(pins) != 1 or not isinstance(pins[0], ast.Call):
        raise Refused("Expected one independent pin for the approved tag")
    pin = pins[0]
    if not isinstance(pin.func, ast.Name) or pin.func.id != "PinnedRelease" or pin.args:
        raise Refused("Unexpected pin format")
    fields = {keyword.arg: ast.literal_eval(keyword.value) for keyword in pin.keywords}
    sha, size = fields.get("sha256"), fields.get("size")
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha):
        raise Refused("Invalid reviewed SHA-256")
    if type(size) is not int or not 0 < size <= 50 * 1024 * 1024:
        raise Refused("Invalid reviewed byte size")
    return Plan(tag, source, sha, size)


def verify(plan: Plan, directory: Path) -> dict[str, bytes]:
    """Verify the exact outer pin, companion metadata and complete inner file manifest."""
    paths = {name: directory / name for name in plan.assets}
    if not all(path.is_file() and not path.is_symlink() for path in paths.values()):
        raise Refused("Missing or unexpected release asset")
    archive_name, digest_name, info_name = plan.assets
    if paths[archive_name].stat().st_size != plan.size:
        raise Refused(f"Bundle size differs from reviewed pin ({plan.size} bytes)")
    data = {name: path.read_bytes() for name, path in paths.items()}
    if hashlib.sha256(data[archive_name]).hexdigest() != plan.sha256:
        raise Refused("Bundle SHA-256 differs from the reviewed integration pin")
    if data[digest_name].decode().split() != [plan.sha256, archive_name]:
        raise Refused("Checksum companion does not match the reviewed pin")
    expected = {"name": archive_name, "version": plan.tag, "sha256": plan.sha256, "size": plan.size}
    if json.loads(data[info_name]) != expected:
        raise Refused("Release metadata does not match the reviewed pin")
    with tarfile.open(paths[archive_name], "r:gz") as tar:
        files = {}
        names: set[str] = set()
        for member in tar:
            path = PurePosixPath(member.name)
            if (
                not path.parts
                or path.parts[0] != plan.name
                or ".." in path.parts
                or member.name in names
                or not (member.isfile() or member.isdir())
            ):
                raise Refused("Unsafe or duplicate member in the verified bundle")
            names.add(member.name)
            if member.isfile():
                handle = tar.extractfile(member)
                if handle is None:
                    raise Refused("Unreadable manifest member")
                files["/".join(path.parts[1:])] = handle.read()
    manifest = files.pop("MANIFEST.sha256", b"").decode()
    actual = {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}
    expected_hashes = {}
    for line in manifest.splitlines():
        sha, sep, name = line.partition("  ")
        if not sep or name in expected_hashes or not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise Refused("Malformed inner manifest")
        expected_hashes[name] = sha
    if actual != expected_hashes or files.get("VERSION") != (plan.tag + "\n").encode():
        raise Refused("Inner manifest or VERSION mismatch")
    if "install-local.sh" not in files:
        raise Refused("Installer absent")
    subprocess.run(["sh", "-n"], input=files["install-local.sh"], check=True)
    print(f"Verified {plan.tag}: {plan.size} bytes, {plan.sha256}, {len(files)} manifest files")
    return data


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.check_output(["git", "-C", str(cwd), *args], text=True).strip()


def build(plan: Plan, output: Path, *, local: bool = False) -> None:
    """Use the exact committed native source and original builder; never rebuild from main."""
    if output.exists() and any(output.iterdir()):
        raise Refused("Output directory must be empty")
    git("merge-base", "--is-ancestor", plan.source, "HEAD")
    os.umask(0o022)
    with tempfile.TemporaryDirectory(prefix="harborline-release-") as tmp:
        checkout = Path(tmp) / "source"
        git("worktree", "add", "--detach", str(checkout), plan.source)
        try:
            if git("rev-parse", "HEAD", cwd=checkout) != plan.source:
                raise Refused("Native source checkout does not match reviewed SHA")
            epoch = git("log", "-1", "--format=%ct", cwd=checkout)
            if local:
                # Local reproduction/diagnostics only. The Actions workflow always uses Docker.
                subprocess.run(
                    ["bash", "scripts/build-bundle.sh", plan.tag],
                    cwd=checkout,
                    check=True,
                    env={
                        **os.environ,
                        "SOURCE_DATE_EPOCH": epoch,
                        "LC_ALL": "C",
                        "TZ": "UTC",
                        "KIOSK_VERSION": plan.tag,
                    },
                )
            else:
                subprocess.run(
                    [
                        "docker",
                        "run",
                        "--rm",
                        "--platform=linux/amd64",
                        "--network=none",
                        "--cap-drop=ALL",
                        "--security-opt=no-new-privileges",
                        "--user",
                        f"{os.getuid()}:{os.getgid()}",
                        "--mount",
                        f"type=bind,src={checkout},dst=/src",
                        "--env",
                        f"SOURCE_DATE_EPOCH={epoch}",
                        "--env",
                        "LC_ALL=C",
                        "--env",
                        "TZ=UTC",
                        IMAGE,
                        "bash",
                        "-ec",
                        "umask 022; tar --version; gzip --version; "
                        'bash /src/scripts/build-bundle.sh "$1"',
                        "bash",
                        plan.tag,
                    ],
                    check=True,
                )
            verify(plan, checkout / "dist")
            output.mkdir(parents=True, exist_ok=True)
            for name in plan.assets:
                shutil.copyfile(checkout / "dist" / name, output / name)
        finally:
            git("worktree", "remove", "--force", str(checkout))
    verify(plan, output)


class GitHub:
    """Use the runner's ephemeral gh authentication; no arbitrary URLs or shell execution."""

    def api(
        self,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        method: str = "GET",
        missing: bool = False,
    ) -> Any:
        command = ["gh", "api", f"repos/{REPO}/{path}", "--method", method]
        if body is not None:
            command += ["--input", "-"]
        proc = subprocess.run(
            command,
            input=json.dumps(body) if body is not None else None,
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode:
            if missing and "HTTP 404" in proc.stderr:
                return None
            raise Refused(f"GitHub {method} {path} failed: {proc.stderr.strip()}")
        return json.loads(proc.stdout)

    def tag_commit(self, tag: str) -> str | None:
        ref = self.api(f"git/ref/tags/{tag}", missing=True)
        if ref is None:
            return None
        obj = ref["object"]
        # Existing annotated tags are accepted only if they resolve to the exact source.
        for _ in range(5):
            if obj["type"] == "commit":
                return str(obj["sha"])
            if obj["type"] != "tag" or not re.fullmatch(r"[a-f0-9]{40}", obj["sha"]):
                break
            obj = self.api(f"git/tags/{obj['sha']}")["object"]
        raise Refused("Release tag is not a verifiable commit")

    def release(self, tag: str) -> dict[str, Any] | None:
        # List using authenticated API: a draft may not be returned by a tag lookup.
        found = []
        for page in range(1, 11):
            rows = self.api(f"releases?per_page=100&page={page}")
            found.extend(row for row in rows if row["tag_name"] == tag)
            if len(rows) < 100:
                if len(found) > 1:
                    raise Refused("Multiple releases claim this tag")
                return found[0] if found else None
        raise Refused("Too many releases to verify uniqueness safely")

    def asset_bytes(self, asset_id: int) -> bytes:
        # gh follows the official asset redirect without constructing or printing a token URL.
        return subprocess.check_output(
            [
                "gh",
                "api",
                f"repos/{REPO}/releases/assets/{asset_id}",
                "-H",
                "Accept: application/octet-stream",
            ]
        )

    def upload(self, tag: str, path: Path) -> None:
        # No --clobber, ever. Existing bytes were independently downloaded and verified.
        subprocess.run(["gh", "release", "upload", tag, str(path), "--repo", REPO], check=True)


def check_tag(gh: GitHub, plan: Plan, *, required: bool = True) -> str | None:
    actual = gh.tag_commit(plan.tag)
    if actual is None and not required:
        return None
    if actual != plan.source:
        raise Refused(
            "Existing release tag is absent or points to a different source; never move it"
        )
    return actual


def check_assets(gh: GitHub, release: dict[str, Any], data: dict[str, bytes]) -> set[str]:
    seen: set[str] = set()
    for asset in release["assets"]:
        name = asset["name"]
        if name in seen or name not in data or asset["size"] != len(data[name]):
            raise Refused(f"Existing release has an unexpected or mismatching asset: {name}")
        if gh.asset_bytes(asset["id"]) != data[name]:
            raise Refused(f"Existing release asset differs from the reviewed bytes: {name}")
        seen.add(name)
    return seen


def publish(plan: Plan, directory: Path, gh: GitHub) -> None:
    """After complete local verification, publish a draft only once all remote bytes match."""
    data = verify(plan, directory)  # No GitHub write (or read) before this gate.
    current_tag = check_tag(gh, plan, required=False)
    release = gh.release(plan.tag)
    if release is not None:
        if current_tag is None or not release["prerelease"]:
            raise Refused("Existing release is not the reviewed fork prerelease")
        existing = check_assets(gh, release, data)
        if not release["draft"]:
            if existing != set(data):
                raise Refused("Published release is incomplete; never modify a published release")
            print("Release already published with all exact reviewed bytes; no changes")
            return
    else:
        if current_tag is None:
            gh.api(
                "git/refs", method="POST", body={"ref": f"refs/tags/{plan.tag}", "sha": plan.source}
            )
        check_tag(gh, plan)
        release = gh.api(
            "releases",
            method="POST",
            body={
                "tag_name": plan.tag,
                "target_commitish": plan.source,
                "name": f"Harborline native trial {plan.tag}",
                "body": (
                    f"Opt-in panel bundle from reviewed source {plan.source}. "
                    f"SHA-256: {plan.sha256}."
                ),
                "draft": True,
                "prerelease": True,
                "make_latest": "false",
            },
        )
        existing = check_assets(gh, release, data)
    if not release["draft"] or not release["prerelease"]:
        raise Refused("Only a verified draft prerelease can receive assets")
    release_id = release["id"]
    for name in plan.assets:
        if name not in existing:
            gh.upload(plan.tag, directory / name)
    check_tag(gh, plan)
    ready = gh.release(plan.tag)
    if (
        ready is None
        or ready["id"] != release_id
        or not ready["draft"]
        or not ready["prerelease"]
        or check_assets(gh, ready, data) != set(data)
    ):
        raise Refused("Draft not complete and byte-verified; left unpublished")
    gh.api(
        f"releases/{release_id}",
        method="PATCH",
        body={"draft": False, "prerelease": True, "make_latest": "false"},
    )
    check_tag(gh, plan)
    final = gh.release(plan.tag)
    if (
        final is None
        or final["id"] != release_id
        or final["draft"]
        or not final["prerelease"]
        or check_assets(gh, final, data) != set(data)
    ):
        raise Refused("Could not verify final published release; inspect it without overwriting")
    print(f"Published and verified {REPO}/releases/tag/{plan.tag}")


def check_context() -> None:
    if (
        os.getenv("GITHUB_REPOSITORY") != REPO
        or os.getenv("GITHUB_REF") != "refs/heads/main"
        or os.getenv("GITHUB_EVENT_NAME") != "workflow_dispatch"
    ):
        raise Refused("Publishing requires an explicit workflow dispatch on the fork's main branch")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "verify", "publish"])
    parser.add_argument("tag", choices=SOURCES)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/harborline-release")
    parser.add_argument("--local", action="store_true", help="Local build diagnostics only")
    args = parser.parse_args()
    try:
        plan = reviewed_plan(args.tag)
        if args.command == "build":
            build(plan, args.output.resolve(), local=args.local)
        elif args.command == "verify":
            verify(plan, args.output.resolve())
        else:
            check_context()
            publish(plan, args.output.resolve(), GitHub())
    except (Refused, subprocess.CalledProcessError, OSError, ValueError) as err:
        raise SystemExit(f"Harborline release refused: {err}") from err


if __name__ == "__main__":
    main()
