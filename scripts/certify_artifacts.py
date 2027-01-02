"""Verify release identity before exercising published distributions."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any


def api(path: str) -> Any:
    """Read GitHub release metadata."""
    return json.loads(subprocess.check_output(["gh", "api", path], text=True))


def require(condition: bool, message: str) -> None:
    """Reject inconsistent publication evidence."""
    if not condition:
        raise ValueError(message)


def main() -> None:
    """Download and verify the exact publication inventory."""
    repo = os.environ["GITHUB_REPOSITORY"]
    version = os.environ["VERSION"]
    revision = os.environ["EXPECTED_SHA"]
    run_id = int(os.environ["PUBLICATION_RUN"])
    release_id = int(os.environ["RELEASE_ID"])
    digest = os.environ["PROVENANCE_SHA256"]
    require(bool(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)), "Invalid version")
    require(bool(re.fullmatch(r"[0-9a-f]{40}", revision)), "Invalid revision")
    require(bool(re.fullmatch(r"[0-9a-f]{64}", digest)), "Invalid digest")
    root = f"repos/{repo}"
    tag = f"v{version}"
    release = api(f"{root}/releases/{release_id}")
    require(
        release["tag_name"] == tag and not release["draft"] and not release["prerelease"],
        "Release mismatch",
    )
    require(api(f"{root}/commits/{tag}")["sha"] == revision, "Tag mismatch")
    run = api(f"{root}/actions/runs/{run_id}")
    require(
        run["head_sha"] == revision
        and run["conclusion"] == "success"
        and run["run_attempt"] == 1
        and run["path"] == ".github/workflows/publish-release.yml",
        "Publication run mismatch",
    )
    names = {
        "wheel-linux-x86-64": f"mathforge-{version}-cp312-cp312-linux_x86_64.whl",
        "wheel-linux-arm64": f"mathforge-{version}-cp312-cp312-linux_aarch64.whl",
        "sdist": f"mathforge-{version}.tar.gz",
        "sdk-source": f"mathforge-sdk-{version}.tar.gz",
    }
    expected = set(names.values()) | {"SHA256SUMS", "forge-provenance.json"}
    assets = release["assets"]
    require(
        len(assets) == len(expected) and {a["name"] for a in assets} == expected,
        "Release inventory mismatch",
    )
    out = Path("verified")
    out.mkdir()
    subprocess.run(
        ["gh", "release", "download", tag, "--repo", repo, "--dir", str(out)], check=True
    )
    require({p.name for p in out.iterdir()} == expected, "Downloaded inventory mismatch")
    raw = (out / "forge-provenance.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "Provenance digest mismatch")
    require(len(raw) <= 1024 * 1024, "Oversized provenance")
    manifest = json.loads(raw)
    require(
        set(manifest)
        == {
            "schema_version",
            "repository",
            "version",
            "tag",
            "revision",
            "workflow",
            "run_id",
            "request_id",
            "artifacts",
        },
        "Unexpected provenance fields",
    )
    require(
        manifest["schema_version"] == 1
        and manifest["repository"] == repo
        and manifest["version"] == version
        and manifest["tag"] == tag
        and manifest["revision"] == revision
        and manifest["run_id"] == run_id
        and manifest["workflow"] == "publish-release.yml",
        "Provenance mismatch",
    )
    require(
        run["display_title"] == "Forge publication / " + manifest["request_id"],
        "Publication correlation mismatch",
    )
    request = manifest["request_id"]
    require(bool(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request)), "Invalid correlation")
    evidence = out.parent / "publication-evidence"
    evidence.mkdir()
    subprocess.run(
        [
            "gh",
            "run",
            "download",
            str(run_id),
            "--repo",
            repo,
            "--name",
            f"forge-provenance-{request}",
            "--dir",
            str(evidence),
        ],
        check=True,
    )
    require(
        {p.name for p in evidence.iterdir()} == {"forge-provenance.json"},
        "Unexpected Actions evidence inventory",
    )
    require(
        (evidence / "forge-provenance.json").read_bytes() == raw,
        "Actions and release provenance differ",
    )
    records = manifest["artifacts"]
    require(
        len(records) == len(names) and {a["id"]: a["file"] for a in records} == names,
        "Manifest inventory mismatch",
    )
    checksums = []
    for item in records:
        require(set(item) == {"id", "file", "size", "sha256"}, "Unexpected artifact fields")
        require(
            type(item["size"]) is int and 0 < item["size"] <= 8 * 1024**3, "Invalid artifact size"
        )
        path = out / item["file"]
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        require(
            actual == item["sha256"] and path.stat().st_size == item["size"],
            "Artifact integrity mismatch",
        )
        checksums.append(f"{actual}  {path.name}")
    require(
        sorted((out / "SHA256SUMS").read_text().splitlines()) == sorted(checksums),
        "Checksum inventory mismatch",
    )
    require(api(f"{root}/releases/{release_id}") == release, "Release changed during download")
    require(api(f"{root}/commits/{tag}")["sha"] == revision, "Tag changed during download")


if __name__ == "__main__":
    main()
