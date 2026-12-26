"""Drop and recreate all database tables. Destructive — local/dev use only.

Usage (from the backend/ directory):
    python ../scripts/reset_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Allow the documented direct script invocation without installing the backend.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.db.models import Base
from app.db.session import get_engine


def main() -> None:
    """Drop every table and recreate the schema from the ORM metadata."""
    engine = get_engine()
    print("Dropping all tables...")
    Base.metadata.drop_all(bind=engine)
    print("Recreating tables...")
    Base.metadata.create_all(bind=engine)
    print("Done.")


if __name__ == "__main__":
    main()
