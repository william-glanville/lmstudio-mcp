import hashlib
import importlib.util
import json
import stat
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build-skill-package.py"
SPEC = importlib.util.spec_from_file_location("build_skill_package", SCRIPT)
package = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(package)


def test_allowlist_baseline_and_skill_structure_pass():
    baseline, allowlist, records = package.validate_baseline_and_source()
    assert baseline["skill_identity"] == "lmstudio-local-delegation"
    assert allowlist[0]["relative_path"] == "SKILL.md"
    assert set(records) == {"SKILL.md"}


def test_normalize_relative_rejects_traversal_and_absolute_paths():
    for value in ("../SKILL.md", "/SKILL.md", "C:/SKILL.md", "D:\\SKILL.md", "./SKILL.md"):
        with pytest.raises(package.UnsafePackageContent):
            package.normalize_relative(value)


def test_archive_rejects_duplicate_and_windows_colliding_paths(tmp_path):
    inventory = [
        {"relative_path": "lmstudio-local-delegation/SKILL.md", "size": 1, "sha256": "x"}
    ]
    archive = tmp_path / "collision.zip"
    with zipfile.ZipFile(archive, "w") as writer:
        writer.writestr("lmstudio-local-delegation/SKILL.md", "a")
        writer.writestr("lmstudio-local-delegation/skill.md", "b")
    with pytest.raises(package.UnsafePackageContent):
        package.extract_and_validate(archive, inventory, tmp_path / "extracted")


def test_archive_rejects_parent_traversal(tmp_path):
    archive = tmp_path / "traversal.zip"
    with zipfile.ZipFile(archive, "w") as writer:
        writer.writestr("../SKILL.md", "unsafe")
    with pytest.raises(package.UnsafePackageContent):
        package.extract_and_validate(archive, [], tmp_path / "extracted")


def test_checksum_rejects_incorrect_value(tmp_path):
    archive = tmp_path / "lmstudio-local-delegation.zip"
    archive.write_bytes(b"archive")
    manifest = tmp_path / "lmstudio-local-delegation.manifest.json"
    manifest.write_text(json.dumps({
        "archive_sha256": "0" * 64,
        "archive_inventory": [],
    }), encoding="utf-8")
    checksum = tmp_path / "lmstudio-local-delegation.sha256"
    checksum.write_text("0" * 64 + "  lmstudio-local-delegation.zip\n", encoding="ascii")
    with pytest.raises(package.ChecksumMismatch):
        package.validate_published_release(tmp_path)


def test_windows_device_and_trailing_name_rejected():
    for value in ("CON.txt", "NUL", "name.", "name "):
        with pytest.raises(package.UnsafePackageContent):
            package.windows_safe_name("lmstudio-local-delegation/" + value)


def test_source_drift_exit_class_exists():
    assert package.SourceBaselineMismatch.exit_code == 3


def test_archive_rejects_symlink_entry(tmp_path):
    archive = tmp_path / "symlink.zip"
    with zipfile.ZipFile(archive, "w") as writer:
        info = zipfile.ZipInfo("lmstudio-local-delegation/SKILL.md")
        info.create_system = 3
        info.external_attr = stat.S_IFLNK << 16
        writer.writestr(info, "SKILL.md")
    with pytest.raises(package.UnsafePackageContent):
        package.extract_and_validate(archive, [], tmp_path / "extracted")


def test_published_manifest_rejects_missing_fields(tmp_path):
    archive = tmp_path / "lmstudio-local-delegation.zip"
    archive.write_bytes(b"archive")
    manifest = tmp_path / "lmstudio-local-delegation.manifest.json"
    manifest.write_text(json.dumps({"schema_version": 1}), encoding="utf-8")
    checksum = tmp_path / "lmstudio-local-delegation.sha256"
    archive_sha256 = hashlib.sha256(b"archive").hexdigest()
    checksum.write_text(archive_sha256 + "  lmstudio-local-delegation.zip\n", encoding="ascii")
    with pytest.raises(package.ManifestMismatch):
        package.validate_published_release(tmp_path)


def test_script_is_stdlib_only():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "import argparse" in text
    assert "import zipfile" in text
    assert "http://" not in text
    assert "https://" not in text
