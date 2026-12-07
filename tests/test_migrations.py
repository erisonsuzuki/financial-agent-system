import os
import subprocess
import tempfile
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect


def test_alembic_upgrade_head_smoke():
    app_dir = Path(__file__).resolve().parents[1] / "app"
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "migration_smoke.db")
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"

        subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(app_dir / "alembic.ini"), "upgrade", "head"],
            check=True,
            cwd=app_dir,
            env=env,
            capture_output=True,
            text=True,
        )

        engine = create_engine(env["DATABASE_URL"])
        inspector = inspect(engine)
        assert inspector.has_table("users")
        assert inspector.has_table("portfolios")
        assert inspector.has_table("assets")
        assert inspector.has_table("transactions")
        assert inspector.has_table("dividends")
