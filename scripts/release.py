"""Collect notices and portable deliverables without tokens, caches or downloaded lyrics."""

import argparse
import hashlib
import json
import shutil
import zipfile
from importlib.metadata import distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist-dir", default="dist/v0.3.1/LyricFlow")
    parser.add_argument("--version", default="0.3.1")
    args = parser.parse_args()
    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    destination = ROOT / args.dist_dir
    if not (destination / "LyricFlow.exe").exists():
        raise SystemExit("Build LyricFlow.spec first")
    for folder in ["extension", "docs"]:
        shutil.copytree(ROOT / folder, destination / folder, dirs_exist_ok=True)
    for name in ["README.md", "README.ru.md", "LICENSE"]:
        shutil.copy2(ROOT / name, destination / name)
    notices = destination / "third-party-licenses"
    manifest = []
    for package in distributions():
        name = package.metadata["Name"]
        manifest.append(
            {
                "name": name,
                "version": package.version,
                "license": package.metadata.get("License-Expression") or package.metadata.get("License"),
            }
        )
        for relative in package.files or []:
            if ".dist-info/" not in str(relative).replace("\\", "/"):
                continue
            if any(
                marker in str(relative).lower()
                for marker in ["/licenses/", "/license", "/copying", "/notice"]
            ):
                source = Path(package.locate_file(relative))
                if source.is_file():
                    target = notices / name / Path(relative).name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
    notices.mkdir(exist_ok=True)
    (notices / "DEPENDENCIES.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    source_archive = release / f"LyricFlow-{args.version}-source.zip"
    files = []
    for folder in [
        "backend",
        "desktop",
        "extension",
        "frontend/src",
        "frontend/dist",
        "tests",
        "scripts",
        "docs",
    ]:
        files.extend(
            path for path in (ROOT / folder).rglob("*") if path.is_file() and "__pycache__" not in path.parts
        )
    files.extend(
        ROOT / name
        for name in [
            "README.md",
            "README.ru.md",
            "LICENSE",
            "pyproject.toml",
            "requirements-lock.txt",
            "LyricFlow.spec",
            "Start-LyricFlow.cmd",
            ".env.example",
            ".gitignore",
            "frontend/package.json",
            "frontend/package-lock.json",
            "frontend/tsconfig.json",
            "frontend/index.html",
        ]
    )
    with zipfile.ZipFile(source_archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(files)):
            archive.write(path, "LyricFlow/" + path.relative_to(ROOT).as_posix())
    extension_archive = release / f"LyricFlow-{args.version}-extension.zip"
    with zipfile.ZipFile(extension_archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in (ROOT / "extension").rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(ROOT).as_posix())
    hashes = []
    for path in [source_archive, extension_archive, destination / "LyricFlow.exe"]:
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + str(path.relative_to(ROOT)))
    (release / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8")
    print("\n".join(str(path) for path in [source_archive, extension_archive, destination / "LyricFlow.exe"]))


if __name__ == "__main__":
    main()
