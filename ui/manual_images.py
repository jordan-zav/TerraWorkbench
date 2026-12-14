"""Local storage and fallback labels for the integrated manual's figures."""

from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import sqlite3
from time import time_ns

from . import _paths

MAX_IMAGE_BYTES = 6 * 1024**2
CACHE_LIMIT_MIB = 32
CACHE_LIMIT_BYTES = CACHE_LIMIT_MIB * 1024**2

ONLINE_LABEL = {"en": "View online", "es": "Ver en línea", "pt": "Ver on-line"}


def figure_placeholder(caption, filename, target, locale):
    label = caption.strip() or filename
    if target:
        label += " · " + ONLINE_LABEL[locale]
    return label, target


def profile_image_cache():
    from qgis.core import QgsApplication

    directory = Path(QgsApplication.qgisSettingsDirPath()) / "cache" / "terraworkbench"
    return ImageCache(directory / "manual-images.sqlite3", _paths.PUBLIC_DOCS_BASE_URL)


class ImageCache:
    """Atomic, least-recently-used storage bounded by encoded image bytes."""

    def __init__(self, path, base_url, limit=CACHE_LIMIT_BYTES):
        self.path = path
        self.version = sha256(base_url.encode("utf-8")).hexdigest()
        self.limit = limit

    @contextmanager
    def _connect(self, create=False):
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        uri = self.path.resolve().as_uri() + ("?mode=rwc" if create else "?mode=rw")
        with closing(sqlite3.connect(uri, uri=True, timeout=0)) as database, database:
            if create:
                database.execute("PRAGMA auto_vacuum = FULL")
                database.execute(
                    "CREATE TABLE IF NOT EXISTS images (version TEXT, url TEXT, "
                    "data BLOB, accessed INTEGER, PRIMARY KEY(version, url))"
                )
            yield database

    def get(self, url):
        if not self.path.is_file():
            return None
        try:
            with self._connect() as database:
                key = (self.version, url)
                row = database.execute(
                    "SELECT data FROM images WHERE version = ? AND url = ?", key
                ).fetchone()
                if not row:
                    return None
                try:
                    database.execute(
                        "UPDATE images SET accessed = ? WHERE version = ? AND url = ?",
                        (time_ns(), *key),
                    )
                    database.commit()
                except sqlite3.OperationalError:
                    database.rollback()
                return row[0]
        except (OSError, sqlite3.Error):
            # A read-only, busy or unavailable profile must not block the reader.
            pass
        return None

    def put(self, url, data):
        if not data or len(data) > min(self.limit, MAX_IMAGE_BYTES):
            return
        try:
            with self._connect(create=True) as database:
                database.execute(
                    "INSERT OR REPLACE INTO images VALUES (?, ?, ?, ?)",
                    (self.version, url, data, time_ns()),
                )
                total = database.execute("SELECT SUM(length(data)) FROM images").fetchone()[0]
                if total <= self.limit:
                    return
                oldest = database.execute(
                    "SELECT rowid, length(data) FROM images ORDER BY accessed, rowid"
                ).fetchall()
                for rowid, size in oldest:
                    database.execute("DELETE FROM images WHERE rowid = ?", (rowid,))
                    total -= size
                    if total <= self.limit:
                        break
        except (OSError, sqlite3.Error):
            pass

    def clear(self):
        """Clear cached figures across URL versions, preserving other plugin data."""
        if self.path.is_file():
            with self._connect() as database:
                database.execute("DELETE FROM images")
