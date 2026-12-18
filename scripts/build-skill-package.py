#!/usr/bin/env python3

import argparse
import hashlib
import json
import re
import shutil
import stat
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPOSITORY / "skills" / "lmstudio-local-delegation"
BASELINE_PATH = REPOSITORY / "packaging" / "skill-source-baseline.json"
ALLOWLIST_PATH = REPOSITORY / "packaging" / "skill-package-allowlist.json"
ARCHIVE_NAME = "lmstudio-local-delegation.zip"
RELEASE_ID = "lmstudio-local-delegation-r1"
FIXED_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


class PackagingError(Exception):
    exit_code = 1


class InvalidAllowlist(PackagingError):
    exit_code = 2


class SourceBaselineMismatch(PackagingError):
    exit_code = 3


class UnsafePackageContent(PackagingError):
    exit_code = 4


class ArchiveConstructionFailure(PackagingError):
    exit_code = 5


class ReproducibilityFailure(PackagingError):
    exit_code = 6


class ManifestMismatch(PackagingError):
    exit_code = 7


class ChecksumMismatch(PackagingError):
    exit_code = 8


class ExtractionFailure(PackagingError):
    exit_code = 9


class PublicationFailure(PackagingError):
    exit_code = 10


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InvalidAllowlist(f"Cannot load JSON from {path}: {exc}") from exc


def normalize_relative(path: str) -> str:
    normalized = unicodedata.normalize("NFC", path)
    normalized = normalized.replace("\\", "/")
    if not normalized or normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        raise UnsafePackageContent(f"Unsafe archive path: {path}")
    if ":" in normalized or normalized.startswith("//"):
        raise UnsafePackageContent(f"Unsafe Windows archive path: {path}")
    parts = normalized.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise UnsafePackageContent(f"Unsafe archive path: {path}")
    return normalized


def windows_safe_name(path: str) -> str:
    basename = path.rsplit("/", 1)[-1]
    if basename.endswith((" ", ".")):
        raise UnsafePackageContent(f"Unsafe Windows trailing name: {path}")
    if re.match(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?$", basename, re.IGNORECASE):
        raise UnsafePackageContent(f"Unsafe Windows device name: {path}")
    return unicodedata.normalize("NFC", path).casefold()


def validate_allowlist() -> list[dict]:
    allowlist = load_json(ALLOWLIST_PATH)
    if allowlist.get("schema_version") != 1:
        raise InvalidAllowlist("Unsupported allowlist schema.")
    if allowlist.get("skill_identity") != "lmstudio-local-delegation":
        raise InvalidAllowlist("Unexpected allowlist skill identity.")
    entries = allowlist.get("entries")
    if not isinstance(entries, list) or not entries:
        raise InvalidAllowlist("Allowlist entries are missing.")

    seen = set()
    folded = set()
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise InvalidAllowlist("Invalid allowlist entry.")
        raw_path = entry.get("relative_path")
        if not isinstance(raw_path, str):
            raise InvalidAllowlist("Allowlist entry has no relative_path.")
        path = normalize_relative(raw_path)
        collision = windows_safe_name(path)
        if path in seen or collision in folded:
            raise InvalidAllowlist(f"Duplicate or colliding allowlist path: {path}")
        seen.add(path)
        folded.add(collision)
        if entry.get("classification") not in {"required", "optional"}:
            raise InvalidAllowlist(f"Invalid classification for {path}")
        if entry.get("executable") is not False:
            raise InvalidAllowlist(f"Executable content is not allowed for {path}")
        result.append({**entry, "relative_path": path})
    required = [e for e in result if e["classification"] == "required"]
    if "SKILL.md" not in {e["relative_path"] for e in required}:
        raise InvalidAllowlist("SKILL.md must be required.")
    return result


def validate_baseline_and_source() -> tuple[dict, list[dict], dict[str, dict]]:
    baseline = load_json(BASELINE_PATH)
    if baseline.get("schema_version") != 1:
        raise InvalidAllowlist("Unsupported source-baseline schema.")
    if baseline.get("skill_identity") != "lmstudio-local-delegation":
        raise InvalidAllowlist("Unexpected source-baseline skill identity.")
    if baseline.get("provenance_classification") not in {
        "HISTORICALLY_VERIFIED",
        "ACCEPTANCE_CORROBORATED",
    }:
        raise SourceBaselineMismatch("Baseline provenance is not releasable.")

    allowlist = validate_allowlist()
    allowed = {entry["relative_path"] for entry in allowlist}
    records = baseline.get("files")
    if not isinstance(records, list):
        raise InvalidAllowlist("Source baseline file inventory is missing.")

    baseline_paths = set()
    results = {}
    for record in records:
        if not isinstance(record, dict):
            raise InvalidAllowlist("Invalid source-baseline record.")
        path = normalize_relative(record["relative_path"])
        if path in baseline_paths:
            raise InvalidAllowlist(f"Duplicate baseline path: {path}")
        baseline_paths.add(path)
        source = SOURCE_DIR / Path(*path.split("/"))
        if not source.is_file() or source.is_symlink():
            raise SourceBaselineMismatch(f"Approved source file missing or unsafe: {path}")
        if path not in allowed:
            raise SourceBaselineMismatch(f"Baseline file is not allowlisted: {path}")
        size = source.stat().st_size
        digest = sha256_file(source)
        if size != record.get("size") or digest != record.get("sha256"):
            raise SourceBaselineMismatch(
                f"Source drift detected for {path}: size or SHA-256 differs."
            )
        results[path] = {"relative_path": path, "size": size, "sha256": digest}

    if baseline_paths != allowed:
        raise SourceBaselineMismatch(
            f"Baseline/allowlist mismatch: baseline={sorted(baseline_paths)}, allowlist={sorted(allowed)}"
        )

    for entry in allowed:
        normalized = SOURCE_DIR / Path(*entry.split("/"))
        if normalized.is_symlink():
            raise UnsafePackageContent(f"Symlink is prohibited: {entry}")

    validate_skill_structure(results)
    return baseline, allowlist, results


def validate_skill_structure(source_records: dict[str, dict]) -> None:
    skill = SOURCE_DIR / "SKILL.md"
    text = skill.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise UnsafePackageContent("SKILL.md has invalid frontmatter.")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise UnsafePackageContent("SKILL.md has unterminated frontmatter.")
    frontmatter = text[4:end]
    if not re.search(r"^name:\s*lmstudio-local-delegation\s*$", frontmatter, re.MULTILINE):
        raise UnsafePackageContent("SKILL.md name is missing or unsupported.")
    if not re.search(r"^description:\s*\S.+$", frontmatter, re.MULTILINE):
        raise UnsafePackageContent("SKILL.md description is missing or unsupported.")
    if "password=" in text.lower() or "owner_credential:" in text.lower():
        raise UnsafePackageContent("Forbidden credential-like content detected.")
    credential_patterns = (
        r"\bapi[_-]?key\b\s*[=:]",
        r"\bpassword\b\s*[=:]",
        r"\bprivate[_ -]?key\b\s*[=:]",
        r"\bbearer\s+[A-Za-z0-9._~-]+",
    )
    if any(re.search(pattern, text, re.IGNORECASE) for pattern in credential_patterns):
        raise UnsafePackageContent("Forbidden credential pattern detected.")
    for forbidden in ("arbitrary shell access", "credential access"):
        if forbidden not in text.lower():
            raise UnsafePackageContent(f"Required security restriction missing: {forbidden}")
    if set(source_records) != {"SKILL.md"}:
        raise UnsafePackageContent("Unexpected Skill resource inventory.")


def validate_staging(staging: Path, source_records: dict[str, dict]) -> dict[str, dict]:
    staged = {}
    for path, record in source_records.items():
        source = SOURCE_DIR / Path(*path.split("/"))
        target = staging / "lmstudio-local-delegation" / Path(*path.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        staged_record = {
            "relative_path": path,
            "size": target.stat().st_size,
            "sha256": sha256_file(target),
        }
        if staged_record != record:
            raise ArchiveConstructionFailure(f"Staging hash mismatch: {path}")
        staged[path] = staged_record
    return staged


def build_archive(staging: Path, output: Path) -> dict:
    try:
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(p for p in staging.rglob("*") if p.is_file()):
                relative = path.relative_to(staging).as_posix()
                if path.is_symlink():
                    raise UnsafePackageContent(f"Symlink cannot be archived: {relative}")
                normalized = normalize_relative(relative)
                windows_safe_name(normalized)
                info = zipfile.ZipInfo(normalized, FIXED_TIMESTAMP)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                info.flag_bits = 0
                info.comment = b""
                archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    except UnsafePackageContent:
        raise
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise ArchiveConstructionFailure(str(exc)) from exc

    inventory = []
    try:
        with zipfile.ZipFile(output, "r") as archive:
            bad = archive.testzip()
            if bad:
                raise ArchiveConstructionFailure(f"Corrupt ZIP member: {bad}")
            for info in archive.infolist():
                normalize_relative(info.filename)
                windows_safe_name(info.filename)
                data = archive.read(info)
                inventory.append({
                    "relative_path": info.filename,
                    "size": len(data),
                    "sha256": sha256_bytes(data),
                })
    except (OSError, zipfile.BadZipFile) as exc:
        raise ArchiveConstructionFailure(str(exc)) from exc
    return {
        "size": output.stat().st_size,
        "sha256": sha256_file(output),
        "inventory": inventory,
    }


def extract_and_validate(archive_path: Path, expected_inventory: list[dict], root: Path) -> None:
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            folded = set()
            seen = set()
            top_levels = set()
            for info in archive.infolist():
                path = normalize_relative(info.filename)
                if stat.S_ISLNK(info.external_attr >> 16):
                    raise UnsafePackageContent(f"Unsafe symlink archive entry: {path}")
                if path in seen:
                    raise UnsafePackageContent(f"Duplicate archive path: {path}")
                seen.add(path)
                collision = windows_safe_name(path)
                if collision in folded:
                    raise UnsafePackageContent(f"Windows archive collision: {path}")
                folded.add(collision)
                top_levels.add(path.split("/", 1)[0])
            if top_levels != {"lmstudio-local-delegation"}:
                raise UnsafePackageContent("Unexpected archive top-level directory.")
            if archive.testzip() is not None:
                raise ExtractionFailure("Archive CRC validation failed.")
            archive.extractall(root)
    except UnsafePackageContent:
        raise
    except (OSError, zipfile.BadZipFile) as exc:
        raise ExtractionFailure(str(exc)) from exc

    extracted = {}
    for path in sorted(seen):
        target = root / Path(*path.split("/"))
        if not target.is_file() or target.is_symlink():
            raise ExtractionFailure(f"Missing extracted file: {path}")
        extracted[path] = {"relative_path": path, "size": target.stat().st_size, "sha256": sha256_file(target)}
    expected = {item["relative_path"]: item for item in expected_inventory}
    if extracted != expected:
        raise ExtractionFailure("Extracted inventory or hashes differ from archive inventory.")


def validate_published_release(release_dir: Path) -> dict:
    archive = release_dir / ARCHIVE_NAME
    manifest = release_dir / "lmstudio-local-delegation.manifest.json"
    checksum = release_dir / "lmstudio-local-delegation.sha256"
    if not all(path.is_file() for path in (archive, manifest, checksum)):
        raise ManifestMismatch("Published release is missing required artifacts.")
    expected_checksum = sha256_file(archive)
    checksum_text = checksum.read_text(encoding="ascii").strip()
    checksum_parts = checksum_text.split()
    if not checksum_parts or not re.fullmatch(r"[0-9a-f]{64}", checksum_parts[0].lower()):
        raise ChecksumMismatch("Invalid SHA-256 checksum file.")
    if checksum_parts[0].lower() != expected_checksum:
        raise ChecksumMismatch("Published ZIP checksum mismatch.")
    data = load_json(manifest)
    required_manifest_fields = {
        "schema_version",
        "skill_identity",
        "release_id",
        "source_snapshot_identifier",
        "snapshot_id",
        "provenance_classification",
        "script_sha256",
        "archive_sha256",
        "archive_size",
        "archive_inventory",
        "source_inventory",
    }
    if data.get("schema_version") != 1:
        raise ManifestMismatch("Unsupported package manifest schema.")
    if data.get("skill_identity") != "lmstudio-local-delegation":
        raise ManifestMismatch("Unexpected manifest skill identity.")
    if not required_manifest_fields.issubset(data):
        raise ManifestMismatch("Published manifest is missing required fields.")
    if not re.fullmatch(r"[0-9a-f]{64}", str(data["script_sha256"]).lower()):
        raise ManifestMismatch("Manifest script SHA-256 is invalid.")
    if data.get("archive_sha256") != expected_checksum:
        raise ManifestMismatch("Published manifest archive SHA-256 mismatch.")
    inventory = data.get("archive_inventory")
    if not isinstance(inventory, list):
        raise ManifestMismatch("Published manifest inventory is missing.")

    with tempfile.TemporaryDirectory(prefix="lm07-validate-") as temp:
        extract_and_validate(archive, inventory, Path(temp))
    return data


def publication_status(output_dir: Path, release_id: str) -> Path:
    releases = output_dir / "releases"
    release_dir = releases / release_id
    if release_dir.exists():
        try:
            validate_published_release(release_dir)
        except PackagingError as exc:
            raise PublicationFailure(
                f"Release directory already exists and is not a valid same package: {exc}"
            ) from exc
        raise PublicationFailure(f"Release directory already exists: {release_dir}")
    return release_dir


def build(args: argparse.Namespace) -> int:
    baseline, _allowlist, source_records = validate_baseline_and_source()

    output_dir = (REPOSITORY / args.output_dir).resolve() if not Path(args.output_dir).is_absolute() else Path(args.output_dir).resolve()
    release_id = args.release_id or RELEASE_ID
    release_dir = publication_status(output_dir, release_id)

    snapshot_source = json.dumps(source_records, sort_keys=True, ensure_ascii=True).encode("utf-8")
    snapshot_id = sha256_bytes(snapshot_source)
    script_hash = sha256_file(Path(__file__).resolve())

    with tempfile.TemporaryDirectory(prefix="lm07-build-") as temp:
        temp_root = Path(temp)
        staging = temp_root / "staging"
        staging.mkdir()
        staged_records = validate_staging(staging, source_records)
        build_a = temp_root / "lmstudio-local-delegation-a.zip"
        build_b = temp_root / "lmstudio-local-delegation-b.zip"
        result_a = build_archive(staging, build_a)
        result_b = build_archive(staging, build_b)
        if result_a["sha256"] != result_b["sha256"] or result_a["size"] != result_b["size"]:
            raise ReproducibilityFailure("Independent archive builds differ.")

        extract_and_validate(build_a, result_a["inventory"], temp_root / "extracted")

        for path, record in source_records.items():
            source = SOURCE_DIR / Path(*path.split("/"))
            if sha256_file(source) != record["sha256"]:
                raise SourceBaselineMismatch(f"Source changed during build: {path}")
        for path, record in staged_records.items():
            staged = staging / "lmstudio-local-delegation" / Path(*path.split("/"))
            if sha256_file(staged) != record["sha256"]:
                raise ArchiveConstructionFailure(f"Staging changed during build: {path}")

        manifest = {
            "schema_version": 1,
            "skill_identity": "lmstudio-local-delegation",
            "release_id": release_id,
            "source_snapshot_identifier": baseline["source_snapshot_identifier"],
            "snapshot_id": snapshot_id,
            "provenance_classification": baseline["provenance_classification"],
            "compression": "deflate",
            "compression_level": 9,
            "fixed_zip_timestamp": "1980-01-01T00:00:00Z",
            "script_sha256": script_hash,
            "archive_sha256": result_a["sha256"],
            "archive_size": result_a["size"],
            "archive_inventory": result_a["inventory"],
            "source_inventory": source_records,
        }

        archive_bytes = build_a.read_bytes()
        manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8") + b"\n"
        checksum_text = f"{result_a['sha256']}  {ARCHIVE_NAME}\n"
        validation_report = (
            "# LM-07 Skill Package Validation\n\n"
            f"- Skill: `lmstudio-local-delegation`\n"
            f"- Release: `{release_id}`\n"
            f"- Source provenance: `{baseline['provenance_classification']}`\n"
            f"- Source baseline: `{BASELINE_PATH.relative_to(REPOSITORY).as_posix()}`\n"
            f"- Allowlist: `{ALLOWLIST_PATH.relative_to(REPOSITORY).as_posix()}`\n"
            f"- Snapshot: `{snapshot_id}`\n"
            f"- Archive SHA-256: `{result_a['sha256']}`\n"
            "- Build A/B: PASS\n"
            "- Safe extraction: PASS\n"
            "- Source drift: PASS\n"
            "- MCP contract: PREVIOUSLY_OFFLINE_VERIFIED\n"
            "- Live inference: NOT RUN\n"
            "- Package installation: NOT RUN\n"
            "- External publication: NOT RUN\n"
        )

        release_dir.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".lm07-publish-", dir=release_dir.parent) as publish_temp:
            staging_release = Path(publish_temp)
            (staging_release / ARCHIVE_NAME).write_bytes(archive_bytes)
            (staging_release / "lmstudio-local-delegation.manifest.json").write_bytes(manifest_bytes)
            (staging_release / "lmstudio-local-delegation.sha256").write_text(checksum_text, encoding="ascii")
            (staging_release / "lmstudio-local-delegation-validation.md").write_text(validation_report, encoding="utf-8")
            try:
                staging_release.rename(release_dir)
            except OSError as exc:
                raise PublicationFailure(str(exc)) from exc

    validate_published_release(release_dir)
    print(json.dumps({
        "release_id": release_id,
        "release_directory": str(release_dir),
        "archive_sha256": result_a["sha256"],
        "snapshot_id": snapshot_id,
        "source_baseline_status": "SOURCE_BASELINE_PASS",
        "package_integrity_status": "PACKAGE_INTEGRITY_PASS",
    }, indent=2))
    return 0


def validate_only(args: argparse.Namespace) -> int:
    source_status = "SOURCE_BASELINE_PASS"
    try:
        validate_baseline_and_source()
    except PackagingError as exc:
        source_status = f"SOURCE_BASELINE_MISMATCH: {exc}"

    output_dir = (REPOSITORY / args.output_dir).resolve() if not Path(args.output_dir).is_absolute() else Path(args.output_dir).resolve()
    releases = output_dir / "releases"
    release_id = args.release_id
    if release_id:
        release_dir = releases / release_id
    else:
        candidates = sorted(path for path in releases.iterdir() if path.is_dir()) if releases.is_dir() else []
        if len(candidates) != 1:
            raise ManifestMismatch("Validation-only requires one release or an explicit --release-id.")
        release_dir = candidates[0]
    validate_published_release(release_dir)
    print(json.dumps({
        "source_baseline_status": source_status,
        "package_integrity_status": "PACKAGE_INTEGRITY_PASS",
        "release_directory": str(release_dir),
    }, indent=2))
    return 0


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        description="Build and validate the LM Studio local-delegation Skill package.",
    )
    cli.add_argument("--output-dir", default="dist", help="Output directory, relative to repository root.")
    cli.add_argument("--release-id", help="Release directory identifier. Default: lmstudio-local-delegation-r1.")
    cli.add_argument("--validate-only", action="store_true", help="Validate an existing release without rebuilding.")
    return cli


def main() -> int:
    args = parser().parse_args()
    try:
        return validate_only(args) if args.validate_only else build(args)
    except PackagingError as exc:
        print(f"ERROR {exc.exit_code}: {exc}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
