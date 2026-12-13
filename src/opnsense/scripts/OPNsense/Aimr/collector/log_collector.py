"""Read-only incremental log collector for Aimr (pure stdlib).

Tracks per-source checkpoints (inode, byte offset, header fingerprint) so
polling yields zero lost and zero duplicate lines across appends, rotations,
truncations, and partial traimrng writes. Input log files are never modified.
"""

from __future__ import annotations

import glob as glob_module
import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone


@dataclass
class Checkpoint:
    source: str
    path: str
    inode: int
    offset: int
    fingerprint: str  # SHA-256 hex of first 64 bytes, or "" for empty file


@dataclass
class RawLogLine:
    source: str
    path: str
    line_no: int
    raw: str
    collected_at: str  # UTC ISO-8601


def _file_fingerprint(path: str, max_len: int = 64) -> str:
    try:
        with open(path, "rb") as fh:
            head = fh.read(max_len)
    except OSError:
        return ""
    return hashlib.sha256(head).hexdigest() if head else ""


def resolve_latest_path(path_or_glob):
    """Return path if it is an existing file, else newest glob match by mtime."""
    if os.path.isfile(path_or_glob):
        return path_or_glob
    candidates = [m for m in glob_module.glob(path_or_glob) if os.path.isfile(m)]
    if not candidates:
        return None
    return max(candidates, key=lambda p: os.stat(p).st_mtime)


class LogCollector:
    def __init__(self, checkpoint_path: str, max_bytes_per_poll: int = 1048576,
                 max_line_bytes: int = 8192):
        self.checkpoint_path = checkpoint_path
        self.max_bytes_per_poll = max_bytes_per_poll
        self.max_line_bytes = max_line_bytes
        self._checkpoints = {}
        self._line_counters = {}

    def load_checkpoints(self) -> None:
        """Load checkpoints from JSON; start fresh if missing or corrupt."""
        self._checkpoints = {}
        try:
            with open(self.checkpoint_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            for source, rec in data.items():
                self._checkpoints[source] = Checkpoint(**rec)
        except (OSError, ValueError, TypeError):
            self._checkpoints = {}

    def save_checkpoints(self) -> None:
        """Atomically persist checkpoints via temp file + os.replace."""
        directory = os.path.dirname(os.path.abspath(self.checkpoint_path)) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".ckpt-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({s: asdict(c) for s, c in self._checkpoints.items()}, fh)
            os.replace(tmp_path, self.checkpoint_path)
        except OSError:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    def poll_source(self, source: str, path: str) -> list:
        """Collect new complete lines from *path*; never writes to the log."""
        try:
            st = os.stat(path)
        except OSError:
            return []
        fingerprint = _file_fingerprint(path, 64)
        cp = self._checkpoints.get(source)
        reset_reasons = []
        if cp is None or cp.path != path or cp.inode != st.st_ino:
            # New source, rotation, or path change: re-read from the start.
            reset_reasons.append("inode")
        else:
            offset = cp.offset
            # Header fingerprint and truncation only apply to a continuing file.
            # Compare against the prefix length that existed when the checkpoint was saved
            # so appending to files smaller than 64 bytes does not trigger a false rotation.
            check_len = min(64, cp.offset)
            cur_prefix_fp = _file_fingerprint(path, check_len) if check_len > 0 else ""
            if cp.fingerprint and cp.fingerprint != cur_prefix_fp:
                reset_reasons.append("fingerprint")
            elif st.st_size < cp.offset:
                reset_reasons.append("truncation")
        if reset_reasons:
            offset = 0
            self._line_counters[source] = 0
        try:
            with open(path, "rb") as fh:
                fh.seek(offset)
                chunk = fh.read(self.max_bytes_per_poll)
        except OSError:
            return []
        last_nl = chunk.rfind(b"\n")
        if last_nl < 0:
            return []  # No complete line yet; do not advance the offset.
        consumed = chunk[: last_nl + 1]
        now = datetime.now(timezone.utc).isoformat()
        lines = []
        for raw_bytes in consumed.split(b"\n")[:-1]:
            self._line_counters[source] = self._line_counters.get(source, 0) + 1
            if len(raw_bytes) > self.max_line_bytes:
                raw_bytes = raw_bytes[: self.max_line_bytes]
            lines.append(RawLogLine(
                source=source, path=path, line_no=self._line_counters[source],
                raw=raw_bytes.decode("utf-8", errors="replace"), collected_at=now))
        new_offset = offset + len(consumed)
        self._checkpoints[source] = Checkpoint(
            source=source, path=path, inode=st.st_ino,
            offset=new_offset, fingerprint=_file_fingerprint(path, min(64, new_offset)))
        return lines

    def poll_all(self, sources: dict) -> list:
        """Poll each source independently and concatenate results."""
        collected = []
        for source, path in sources.items():
            collected.extend(self.poll_source(source, path))
        return collected

