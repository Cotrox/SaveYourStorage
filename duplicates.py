"""Find exact duplicates and move reviewed copies to a recoverable folder."""

import hashlib
import os
import stat
import tempfile
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from scanner import IMAGE_EXTENSIONS, QUARANTINE_DIR_NAME, VIDEO_EXTENSIONS

AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".opus", ".m4a", ".aac", ".flac"}
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".tsv", ".log", ".json", ".xml", ".ini", ".srt"}


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def signature(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


@dataclass(frozen=True)
class DuplicateFile:
    id: str
    path: Path
    info: os.stat_result

    def check(self, root):
        relative = self.path.relative_to(root)
        for directory in (root, *self.path.parents[:len(relative.parts) - 1]):
            info = directory.lstat()
            if is_link(info) or not stat.S_ISDIR(info.st_mode):
                raise OSError("La cartella è cambiata. Ripeti la scansione.")

        current = self.path.lstat()
        if (is_link(current) or not stat.S_ISREG(current.st_mode)
                or current.st_nlink != 1 or signature(current) != signature(self.info)
                or current.st_ctime_ns != self.info.st_ctime_ns):
            raise OSError("Il file è cambiato. Ripeti la scansione.")

    def digest(self, root):
        self.check(root)
        with self.path.open("rb") as source:
            # Windows can report different ctimes for lstat and fstat.
            if signature(os.fstat(source.fileno())) != signature(self.info):
                raise OSError("Il file è cambiato. Ripeti la scansione.")
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        self.check(root)
        return digest

    def preview_kind(self):
        extension = self.path.suffix.lower()
        if extension in IMAGE_EXTENSIONS:
            return "image"
        if extension in VIDEO_EXTENSIONS:
            return "video"
        if extension in AUDIO_EXTENSIONS:
            return "audio"
        if extension in TEXT_EXTENSIONS:
            return "text"
        return None

    def describe(self, root):
        return {
            "id": self.id,
            "name": self.path.name,
            "relative_path": str(self.path.relative_to(root)),
            "directory": str(self.path.parent),
            "modified": self.info.st_mtime,
            "preview": self.preview_kind(),
        }


class DuplicateReport:
    def __init__(self, root, groups, scanned, skipped, warnings):
        self.id = uuid.uuid4().hex
        self.root = root
        self.groups = groups
        self.scanned = scanned
        self.skipped = skipped
        self.warnings = warnings

    def describe(self):
        return {
            "id": self.id,
            "root": str(self.root),
            "scanned": self.scanned,
            "skipped": self.skipped,
            "warnings": self.warnings,
            "groups": [{
                "id": digest,
                "size": files[0].info.st_size,
                "files": [file.describe(self.root) for file in files],
            } for digest, files in self.groups.items()],
        }

    def preview(self, group_id, file_id):
        for file in self.groups.get(group_id, ()):
            if file.id == file_id and file.preview_kind():
                file.check(self.root)
                return file
        raise ValueError("Anteprima non disponibile.")

    def quarantine(self, selection):
        if not isinstance(selection, dict) or not selection:
            raise ValueError("Seleziona almeno una copia.")

        planned = []
        for digest, ids in selection.items():
            files = self.groups.get(digest)
            if (not files or not isinstance(ids, list) or not ids
                    or any(not isinstance(file_id, str) for file_id in ids)):
                raise ValueError("La selezione non corrisponde al report.")
            selected = set(ids)
            if not selected < {file.id for file in files}:
                raise ValueError("Mantieni almeno una copia per gruppo.")
            planned.append((digest, files, selected))

        destination = None
        moved = []
        errors = []
        for digest, files, selected in planned:
            keepers = [file for file in files if file.id not in selected]
            try:
                keeper = next(file for file in keepers if matches(file, self.root, digest))
            except StopIteration:
                errors.append("Nessuna copia da mantenere è ancora valida per il gruppo di "
                              f"{keepers[0].path.relative_to(self.root)}. Ripeti la scansione.")
                continue

            remaining = []
            for file in files:
                if file.id not in selected:
                    remaining.append(file)
                    continue
                relative = file.path.relative_to(self.root)
                try:
                    if file.digest(self.root) != digest:
                        raise OSError("Il contenuto è cambiato. Ripeti la scansione.")
                    if destination is None:
                        quarantine = self.root / QUARANTINE_DIR_NAME
                        quarantine.mkdir(exist_ok=True)
                        if is_link(quarantine.lstat()):
                            raise OSError("La quarantena deve essere una cartella locale.")
                        destination = Path(tempfile.mkdtemp(prefix="sessione-", dir=quarantine))
                    target = destination / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    keeper.check(self.root)
                    file.check(self.root)
                    file.path.rename(target)
                except OSError as exc:
                    remaining.append(file)
                    errors.append(f"{relative} — {exc}")
                else:
                    moved.append(file.id)

            if len(remaining) > 1:
                self.groups[digest] = remaining
            else:
                del self.groups[digest]

        return {"moved": moved, "errors": errors, "destination": str(destination or "")}


def matches(file, root, digest):
    try:
        return file.digest(root) == digest
    except OSError:
        return False


def scan_duplicates(path):
    root = Path(path).absolute()
    if is_link(root.lstat()) or not root.is_dir():
        raise ValueError("Scegli una cartella locale.")
    root = root.resolve()
    if any(part.casefold() == QUARANTINE_DIR_NAME.casefold() for part in root.parts):
        raise ValueError("Scegli una cartella fuori dalla quarantena.")

    warnings = []
    skipped = 0

    def record_error(exc, path):
        nonlocal skipped
        skipped += 1
        if len(warnings) < 30:
            warnings.append(f"{path} — {exc}")

    by_size = defaultdict(list)
    scanned = 0
    for folder, directories, filenames in os.walk(root, onerror=lambda exc: record_error(exc, exc.filename)):
        base = Path(folder)
        for name in directories[:]:
            try:
                if name.casefold() == QUARANTINE_DIR_NAME.casefold() or is_link((base / name).lstat()):
                    directories.remove(name)
                    skipped += 1
            except OSError as exc:
                directories.remove(name)
                record_error(exc, base / name)
        for name in filenames:
            path = base / name
            try:
                info = path.lstat()
                if is_link(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    skipped += 1
                    continue
                by_size[info.st_size].append(DuplicateFile(str(scanned), path, info))
                scanned += 1
            except OSError as exc:
                record_error(exc, path)

    by_hash = defaultdict(list)
    for files in by_size.values():
        if len(files) < 2:
            continue
        for file in files:
            try:
                by_hash[file.digest(root)].append(file)
            except OSError as exc:
                record_error(exc, file.path)

    groups = []
    for digest, files in by_hash.items():
        if len(files) > 1:
            files.sort(key=lambda file: (len(file.path.relative_to(root).parts),
                                         file.info.st_mtime_ns, str(file.path).casefold()))
            groups.append((digest, files))
    groups.sort(key=lambda group: group[1][0].info.st_size * (len(group[1]) - 1), reverse=True)
    return DuplicateReport(root, dict(groups), scanned, skipped, warnings)
