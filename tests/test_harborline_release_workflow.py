"""Verify release policy and draft/asset behavior without ever contacting GitHub."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "harborline_release", ROOT / "scripts/harborline-release.py"
)
assert SPEC and SPEC.loader
release = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = release
SPEC.loader.exec_module(release)


class FakeGitHub:
    """In-memory release/asset operations. No network or credentials."""

    def __init__(self, source):
        self.source = source
        self.tag = None
        self.row = None
        self.assets = {}
        self.writes = []
        self.fail_upload = False

    def tag_commit(self, tag):
        return self.tag

    def release(self, tag):
        return self.row

    def asset_bytes(self, asset_id):
        return self.assets[asset_id]

    def api(self, path, *, method, body):
        self.writes.append((method, path))
        if path == "git/refs":
            self.tag = body["sha"]
        elif path == "releases":
            self.row = {**body, "id": 7, "assets": []}
        elif path == "releases/7":
            self.row.update(body)
        else:
            raise AssertionError(path)
        return self.row

    def upload(self, tag, path):
        if self.fail_upload:
            raise release.Refused("interrupted upload")
        self.writes.append(("UPLOAD", path.name))
        assert self.row["draft"]
        assert path.name not in {a["name"] for a in self.row["assets"]}
        data = path.read_bytes()
        ident = len(self.assets) + 1
        self.assets[ident] = data
        self.row["assets"].append({"name": path.name, "size": len(data), "id": ident})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        tag = "v1.7.7-harborline.9"
        name = f"brilliant-ha-kiosk-{tag}"
        archive = self.directory / (name + ".tar.gz")
        files = {"VERSION": (tag + "\n").encode(), "install-local.sh": b"#!/bin/sh\nexit 0\n"}
        files["MANIFEST.sha256"] = "".join(
            f"{hashlib.sha256(raw).hexdigest()}  {path}\n" for path, raw in files.items()
        ).encode()
        with tarfile.open(archive, "w:gz") as tar:
            for path, content in files.items():
                member = tarfile.TarInfo(name + "/" + path)
                member.size = len(content)
                tar.addfile(member, io.BytesIO(content))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.plan = release.Plan(tag, "a" * 40, digest, archive.stat().st_size)
        _, sha_name, info_name = self.plan.assets
        (self.directory / sha_name).write_text(f"{digest}  {archive.name}\n")
        (self.directory / info_name).write_text(
            json.dumps(
                {"name": archive.name, "version": tag, "sha256": digest, "size": self.plan.size}
            )
        )
        self.gh = FakeGitHub(self.plan.source)

    def publish(self):
        release.publish(self.plan, self.directory, self.gh)

    def test_initial_publish_then_verified_noop(self):
        self.publish()
        assert self.gh.tag == self.plan.source
        assert self.gh.row["draft"] is False
        assert self.gh.row["prerelease"] is True
        assert self.gh.row["make_latest"] == "false"
        assert len(self.gh.assets) == 3
        assert self.gh.writes[0] == ("POST", "git/refs")
        assert self.gh.writes[-1] == ("PATCH", "releases/7")
        before = list(self.gh.writes)
        self.publish()
        assert self.gh.writes == before

    def test_wrong_existing_tag_refuses_before_write(self):
        self.gh.tag = "b" * 40
        with self.assertRaises(release.Refused):
            self.publish()
        assert not self.gh.writes

    def test_mismatched_bundle_refuses_before_write(self):
        archive = self.directory / self.plan.assets[0]
        data = bytearray(archive.read_bytes())
        data[-1] ^= 1
        archive.write_bytes(data)
        with self.assertRaisesRegex(release.Refused, "SHA-256"):
            self.publish()
        assert not self.gh.writes

    def test_mismatched_size_and_companion_refuse_before_write(self):
        archive = self.directory / self.plan.assets[0]
        raw = archive.read_bytes()
        archive.write_bytes(raw + b"bad")
        with self.assertRaisesRegex(release.Refused, "size"):
            self.publish()
        archive.write_bytes(raw)
        (self.directory / self.plan.assets[1]).write_text("wrong")
        with self.assertRaisesRegex(release.Refused, "companion"):
            self.publish()
        assert not self.gh.writes

    def test_interrupted_draft_resumes_without_replacing_existing_bytes(self):
        self.gh.fail_upload = True
        with self.assertRaises(release.Refused):
            self.publish()
        assert self.gh.row["draft"]
        self.gh.fail_upload = False
        self.gh.upload(self.plan.tag, self.directory / self.plan.assets[0])
        self.publish()
        assert self.gh.row["draft"] is False
        assert self.gh.writes.count(("UPLOAD", self.plan.assets[0])) == 1

    def test_published_asset_mismatch_never_overwrites(self):
        self.publish()
        self.gh.assets[1] = b"x" * len(self.gh.assets[1])
        before = list(self.gh.writes)
        with self.assertRaisesRegex(release.Refused, "differs"):
            self.publish()
        assert self.gh.writes == before

    def test_extra_or_incomplete_published_asset_never_mutates(self):
        self.publish()
        before = list(self.gh.writes)
        missing = self.gh.row["assets"].pop()
        with self.assertRaisesRegex(release.Refused, "incomplete"):
            self.publish()
        self.gh.row["assets"].append({**missing, "name": "unexpected.txt"})
        with self.assertRaisesRegex(release.Refused, "unexpected"):
            self.publish()
        assert self.gh.writes == before

    def test_reviewed_catalog_has_exact_pin_and_source(self):
        plan = release.reviewed_plan("v1.7.7-harborline.1")
        assert plan.source == "f1d561f62bd13bcffb22255a479f108f7ed654b3"
        assert plan.size == 1880113
        assert plan.sha256 == "cf9bf3bec5faf92483307f8bf4989d270c5271ddd3166b07834b1269b6336cdc"
        new = release.reviewed_plan("v1.7.8-harborline.1")
        assert new.source == "15c920e0341718f6f68618064393ab33b35621f8"
        assert new.size == 1894211
        assert new.sha256 == "b3f74cfdf485f83b6ad8865be8234887eeacf992e3e0338b0bdcabd58238bc6c"
        screensaver = release.reviewed_plan("v1.7.8-harborline.2")
        assert screensaver.source == "34b7349d6d29740798c34710007ee2ef539c1ffd"
        assert screensaver.size == 1899519
        assert (
            screensaver.sha256 == "afde2ef58fadf19552b01273ca9c1a659d32a5229e79cbf0449a4cd0d2eb6c07"
        )
        room_first = release.reviewed_plan("v1.7.8-harborline.3")
        assert room_first.source == "2e33731ae15337bafbc930b4462e53e3ed24ae15"
        assert room_first.size == 1938279
        assert (
            room_first.sha256 == "1a6cae85bc4cdd26105fd33786745de2e73de04a4d424583750628e32dd09e15"
        )
        fixes = release.reviewed_plan("v1.7.8-harborline.4")
        assert fixes.source == "f29706c28cdda5dd43c7a01cd1ba2ddda4cfeb06"
        assert fixes.size == 1953731
        assert fixes.sha256 == "42aca506a22affb333d331738071d1a6937c92bfd177f716990c37ac4f9ee893"
        panel = release.reviewed_plan("v1.7.8-harborline.5")
        assert panel.source == "0ff218ff0b347da56239833f8e3fc32611a9e565"
        assert panel.size == 1956768
        assert panel.sha256 == "824b3b8578808ac2fa24f84f75d6d23cf90293d61bd515a14509887ad8a50ef0"
        with self.assertRaises(release.Refused):
            release.reviewed_plan("v1.7.8-harborline.6")
        with self.assertRaises(release.Refused):
            release.reviewed_plan("v1.7.7")
        with self.assertRaises(release.Refused):
            release.reviewed_plan("v1.7.7-harborline.2")

    def test_context_is_fork_main_manual_dispatch_only(self):
        permitted = {
            "GITHUB_REPOSITORY": release.REPO,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
        }
        with patch.dict(os.environ, permitted, clear=True):
            release.check_context()
        for key, value in (
            ("GITHUB_REPOSITORY", "other/project"),
            ("GITHUB_REF", "refs/heads/other"),
            ("GITHUB_EVENT_NAME", "pull_request"),
        ):
            with (
                patch.dict(os.environ, {**permitted, key: value}, clear=True),
                self.assertRaises(release.Refused),
            ):
                release.check_context()

    def test_workflow_is_read_only_unless_explicitly_confirmed(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/harborline-release.yml").read_text())
        assert set(workflow["on"]) == {"workflow_dispatch"}
        inputs = workflow["on"]["workflow_dispatch"]["inputs"]
        assert inputs["publish"]["default"] is False
        assert set(inputs["tag"]["options"]) == set(release.SOURCES)
        assert inputs["tag"]["default"] == "v1.7.8-harborline.5"
        assert workflow["permissions"] == {"contents": "read"}
        verify = workflow["jobs"]["verify"]
        publish = workflow["jobs"]["publish"]
        assert "permissions" not in verify and "GH_TOKEN" not in str(verify)
        assert publish["permissions"] == {"contents": "write"}
        assert publish["needs"] == "verify" and "inputs.publish" in publish["if"]
        for job in (verify, publish):
            assert release.REPO in job["if"]
            assert "refs/heads/main" in job["if"]
            assert "workflow_dispatch" in job["if"]
            assert job["steps"][0]["with"]["persist-credentials"] is False
        assert "--local" not in str(verify)
        assert "build" in str(verify) and "publish" in str(publish)
        official = (ROOT / ".github/workflows/release.yml").read_text()
        assert "'-harborline.'" in official
