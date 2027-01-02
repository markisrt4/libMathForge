"""Build revision-bound independent release artifacts."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import tomllib


def main() -> None:
    """Build source artifacts and aggregate wheels from this publication run."""
    version = os.environ["VERSION"]
    revision = os.environ["EXPECTED_SHA"]
    request = os.environ["REQUEST_ID"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid release version")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid revision")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request):
        raise ValueError("Invalid request identifier")
    metadata = tomllib.loads(Path("pyproject.toml").read_text())
    if metadata["project"]["version"] != version:
        raise ValueError("Version mismatch")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != revision:
        raise ValueError("Revision mismatch")
    if not Path("CMakeLists.txt").is_file():
        raise ValueError("Native SDK missing")
    dist = Path("dist")
    dist.mkdir()
    subprocess.run([sys.executable, "-m", "build", "--sdist", "--outdir", str(dist)], check=True)
    sdk = f"mathforge-sdk-{version}.tar.gz"
    subprocess.run(
        [
            "git",
            "archive",
            "--format=tar.gz",
            f"--output={dist / sdk}",
            f"--prefix=mathforge-sdk-{version}/",
            revision,
            "CMakeLists.txt",
            "cmake",
            "include",
            "src",
            "tests",
            "benchmarks",
            "scripts",
            "python",
            "pyproject.toml",
            "LICENSE",
            "CHANGELOG.md",
            "docs",
        ],
        check=True,
    )
    names = {
        "sdist": f"mathforge-{version}.tar.gz",
        "sdk-source": sdk,
        "wheel-linux-x86-64": f"mathforge-{version}-cp312-cp312-linux_x86_64.whl",
        "wheel-linux-arm64": f"mathforge-{version}-cp312-cp312-linux_aarch64.whl",
    }
    for architecture, identifier in (("x86_64", "wheel-linux-x86-64"), ("aarch64", "wheel-linux-arm64")):
        wheel_dir = Path("release-wheels") / architecture
        name = names[identifier]
        if {p.name for p in wheel_dir.iterdir()} != {name}:
            raise ValueError(f"Unexpected wheel inventory for {architecture}")
        shutil.copyfile(wheel_dir / name, dist / name)
    if {p.name for p in dist.iterdir()} != set(names.values()):
        raise ValueError("Unexpected release inventory")
    artifacts = []
    for identifier, name in names.items():
        path = dist / name
        artifacts.append(
            {
                "id": identifier,
                "file": name,
                "size": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    (dist / "SHA256SUMS").write_text(
        "".join(f"{item['sha256']}  {item['file']}\n" for item in artifacts),
        encoding="ascii",
    )
    manifest = {
        "schema_version": 1,
        "repository": os.environ["GITHUB_REPOSITORY"],
        "version": version,
        "tag": f"v{version}",
        "revision": revision,
        "workflow": "publish-release.yml",
        "run_id": int(os.environ["GITHUB_RUN_ID"]),
        "request_id": request,
        "artifacts": artifacts,
    }
    (dist / "forge-provenance.json").write_text(
        json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
