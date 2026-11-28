"""Create four disjoint technical upload ZIPs and verify their merged contents."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/sprint3-week1-2026-11-26"
MEMBERS = ("Jiaqi", "Yunze", "Jilong", "Haodong")


def files(folder):
    return {p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"}}


def assignments():
    required = (files("src") | files("tests") | files("models/sprint3") |
                files("models/operational") | files("docs/sprint-3"))
    required |= {"README.md", "Run-Sprint3.cmd", "tools/build_sprint3_models.py",
                 "tools/run_sprint3_validation.py", "tools/run_sprint3_manual.py",
                 "tools/package_sprint3_week1.py", "tools/verify_sprint3_delivery.py"}
    # Include the immutable inputs used by the new generator; no historical file is rewritten.
    required |= {"tools/build_sprint2_executable.py"}
    assigned = {m: set() for m in MEMBERS}
    for relative in sorted(required):
        name = PurePosixPath(relative).name
        if relative.startswith("models/sprint3/F1-") or relative in {
                "tools/build_sprint3_models.py", "docs/sprint-3/traceability.md", "docs/sprint-3/traceability.json"}:
            member = "Jiaqi"
        elif "/forms/" in relative or name in {"test_sprint3_runtime.py", "test_f1.py"}:
            member = "Jilong"
        elif relative.startswith("docs/sprint-3/evidence/") or relative.startswith("tests/") or name in {
                "run_sprint3_validation.py", "package_sprint3_week1.py", "verify_sprint3_delivery.py", "lesp-decisions.md"}:
            member = "Haodong"
        else:
            member = "Yunze"
        assigned[member].add(relative)
    counts = Counter(p for paths in assigned.values() for p in paths)
    assert all(count == 1 for count in counts.values()) and set(counts) == required
    for relative in required:
        path = PurePosixPath(relative)
        assert not path.is_absolute() and ".." not in path.parts
        assert not any(part in {"work", "outputs", ".git", ".aws", ".codex", ".agents"} for part in path.parts)
        assert path.suffix.lower() not in {".db", ".sqlite3", ".zip", ".pem", ".key"}
        assert not path.name.startswith(".env")
        assert (ROOT / relative).is_file(), relative
    return assigned


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(check_only=False):
    assigned = assignments()
    verification = json.loads((ROOT / "docs/sprint-3/evidence/delivery-check.json").read_text(encoding="utf-8"))
    assert verification["allPassed"] and verification["engineExecuted"]
    OUT.mkdir(parents=True, exist_ok=True)
    summaries = []
    for member, paths in assigned.items():
        destination = OUT / f"{member}-Sprint3-Week1.zip"
        expected = {p: digest((ROOT / p).read_bytes()) for p in sorted(paths)}
        manifest = {"uploadPackage": member, "date": "2026-11-26", "files": expected,
                    "meaning": "Technical upload partition; not a claim of personal authorship or review"}
        if not check_only:
            with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("READ-FIRST.txt", "Upload the contents of repo-root at the existing repository root, preserving paths.\nDo not upload the ZIP, the repo-root wrapper, this guide or manifest.json.\nAll four packages are required for the complete update.\nPackage names allocate uploads, not personal authorship. Review and run your files before submitting.\n")
                z.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
                for relative in sorted(paths):
                    z.write(ROOT / relative, "repo-root/" + relative)
        with zipfile.ZipFile(destination) as z:
            actual = {n[len("repo-root/"):]: digest(z.read(n)) for n in z.namelist() if n.startswith("repo-root/")}
            assert actual == expected, member + " ZIP does not match current source"
        summaries.append({"package": destination.name, "files": len(paths), "bytes": destination.stat().st_size,
                          "sha256": digest(destination.read_bytes())})
    # Verify a clean merge outside the source tree. Each run receives a new directory.
    import tempfile
    with tempfile.TemporaryDirectory(prefix="sprint3-merged-", dir=ROOT / "work") as tmp:
        merged = Path(tmp)
        seen = set()
        for member in MEMBERS:
            with zipfile.ZipFile(OUT / f"{member}-Sprint3-Week1.zip") as z:
                for name in z.namelist():
                    if not name.startswith("repo-root/"):
                        continue
                    relative = name[len("repo-root/"):]
                    assert relative not in seen
                    seen.add(relative)
                    target = (merged / relative).resolve()
                    assert target.is_relative_to(merged.resolve())
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(name))
        import os
        env = os.environ.copy()
        env.update(PYTHONPATH=str(merged / "src"), PYTHONDONTWRITEBYTECODE="1")
        checks = []
        for command in (["tools/build_sprint3_models.py", "--check"], ["-m", "unittest", "discover", "-s", "tests", "-v"]):
            result = subprocess.run([sys.executable, "-B", *command], cwd=merged, env=env,
                                    capture_output=True, text=True, encoding="utf-8", errors="replace")
            checks.append({"command": "python " + " ".join(command), "exitCode": result.returncode})
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
        summary = {"allPackagesMatchSource": True, "allMergedChecksPassed": True,
                   "disjointPaths": len(seen), "checks": checks, "packages": summaries}
    (OUT / "package-check.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if not check_only:
        with zipfile.ZipFile(OUT / "All-Four-Sprint3-Week1.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for item in summaries:
                z.write(OUT / item["package"], item["package"])
            z.write(OUT / "package-check.json", "package-check.json")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    run(parser.parse_args().check)
