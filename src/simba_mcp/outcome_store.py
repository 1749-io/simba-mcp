"""Private, bounded storage for optional hosted outcome measurements."""

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import stat
import time
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

COOKIE = "__Secure-simba-mcp-outcome"
SESSION_SECONDS = 1800
MAX_SESSIONS = 8192
RETENTION_DAYS = 65
_FILE_DATE = re.compile(r"outcomes-(\d{4}-\d{2}-\d{2})\.jsonl\Z")


class OutcomeStore:
    def __init__(self, directory: str):
        self.directory = Path(directory)
        self._last_prune = None

    def _check_directory(self):
        self.directory.mkdir(mode=0o700, exist_ok=True)
        info = self.directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or (os.name == "posix" and info.st_mode & 0o077):
            raise OSError("A private outcome directory is required.")

    def _open(self, name: str):
        fd = os.open(
            self.directory / name,
            os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or (os.name == "posix" and info.st_mode & 0o077):
            os.close(fd)
            raise OSError("A private regular file is required.")
        return fd

    def append(self, event):
        self._check_directory()
        day = date.fromisoformat(event["at"][:10])
        today = datetime.now(UTC).date()
        if self._last_prune != today:
            self.prune(today)
            self._last_prune = today
        fd = self._open(f"outcomes-{day.isoformat()}.jsonl")
        try:
            # One short O_APPEND write per row, shared by all local workers.
            line = (json.dumps(event, separators=(",", ":")) + "\n").encode()
            if os.write(fd, line) != len(line):
                raise OSError("Incomplete outcome record.")
        finally:
            os.close(fd)

    def prune(self, today=None):
        """Delete expired receipts and old daily files, also usable when traffic stops."""
        if not self.directory.exists():
            return
        self._check_directory()
        cutoff = (today or datetime.now(UTC).date()) - timedelta(days=RETENTION_DAYS - 1)
        for path in self.directory.glob("outcomes-*.jsonl"):
            match = _FILE_DATE.fullmatch(path.name)
            if match and match[1] < cutoff.isoformat():
                path.unlink(missing_ok=True)
        if (self.directory / "session-receipts.sqlite").is_file():
            with closing(self._sessions()) as db, db:
                # On first initialization another worker may still be creating the table.
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='sessions'").fetchone():
                    db.execute("DELETE FROM sessions WHERE expires <= ?", (int(time.time()),))

    def _sessions(self):
        self._check_directory()
        os.close(self._open("session-receipts.sqlite"))
        return sqlite3.connect(self.directory / "session-receipts.sqlite", timeout=0.2)

    @staticmethod
    def _receipt(nonce, bearer):
        # The random secret changes on every initialize. Neither input nor a
        # stable account/bearer fingerprint can be recovered from the table.
        return hmac.digest(bytes.fromhex(nonce), bearer.encode(), hashlib.sha256)

    def start_session(self, bearer, family, version):
        nonce = secrets.token_hex(32)
        now = int(time.time())
        with closing(self._sessions()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS sessions
                (receipt BLOB PRIMARY KEY, session_id TEXT, family TEXT, version TEXT,
                 expires INTEGER NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS expiry ON sessions(expires)")
            db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, ?, ?)",
                (
                    self._receipt(nonce, bearer),
                    secrets.token_hex(16),
                    family,
                    version,
                    now + SESSION_SECONDS,
                ),
            )
            db.execute(
                "DELETE FROM sessions WHERE rowid IN "
                "(SELECT rowid FROM sessions ORDER BY expires DESC, rowid DESC LIMIT -1 OFFSET ?)",
                (MAX_SESSIONS,),
            )
        return nonce

    def session(self, nonce, bearer):
        if not bearer or not nonce or not re.fullmatch(r"[a-f0-9]{64}", nonce):
            return None
        if not (self.directory / "session-receipts.sqlite").is_file():
            return None
        with closing(self._sessions()) as db:
            return db.execute(
                "SELECT session_id, family, version FROM sessions WHERE receipt = ? AND expires > ?",
                (self._receipt(nonce, bearer), int(time.time())),
            ).fetchone()
