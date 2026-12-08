import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import hub_cutover420 as cutover

sys.path.pop(0)


def fixture(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE alembic_version (version_num TEXT);"
            "INSERT INTO alembic_version VALUES ('0029');"
            "CREATE TABLE fixture (id INTEGER PRIMARY KEY, value TEXT);"
            "INSERT INTO fixture VALUES (1, 'retained');"
        )
        db.commit()


def migrate(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "UPDATE alembic_version SET version_num='0040';"
            "CREATE TABLE added (value TEXT);"
        )
        db.commit()


def test_exact_restored_checkpoint_rehearsal_never_writes_live(tmp_path):
    live, restored, scratch = (tmp_path / name for name in ("live", "restored", "scratch"))
    fixture(live)
    fixture(restored)
    report = cutover.verify_and_rehearse(live, restored, scratch, migrate)
    assert report["restoredCheckpointMatchesLiveAtBothChecks"]
    assert report["existingRowsPreserved"]
    assert not report["cutoverAuthorized"]
    assert not report["independentBackupCustodyVerified"]
    assert cutover.snapshot(live)[0] == cutover.snapshot(restored)[0] == "0029"


def test_stale_or_alias_checkpoint_refused(tmp_path):
    live, restored = tmp_path / "live", tmp_path / "restored"
    fixture(live)
    fixture(restored)
    with pytest.raises(ValueError, match="DISTINCT"):
        cutover.compare_checkpoint(live, live)
    with closing(sqlite3.connect(restored)) as db:
        db.execute("UPDATE fixture SET value='stale'")
        db.commit()
    with pytest.raises(ValueError, match="DIFFERS"):
        cutover.compare_checkpoint(live, restored)


def test_schema_drift_refused_even_with_identical_rows(tmp_path):
    live, restored = tmp_path / "live", tmp_path / "restored"
    fixture(live)
    fixture(restored)
    with closing(sqlite3.connect(restored)) as db:
        db.execute("CREATE INDEX extra_index ON fixture(value)")
        db.commit()
    with pytest.raises(ValueError, match="DIFFERS"):
        cutover.compare_checkpoint(live, restored)


def test_live_write_during_rehearsal_refused(tmp_path):
    live, restored, scratch = (tmp_path / name for name in ("live", "restored", "scratch"))
    fixture(live)
    fixture(restored)

    def concurrent(path):
        migrate(path)
        with closing(sqlite3.connect(live)) as db:
            db.execute("UPDATE fixture SET value='new'")
            db.commit()

    with pytest.raises(ValueError, match="DIFFERS"):
        cutover.verify_and_rehearse(live, restored, scratch, concurrent)
