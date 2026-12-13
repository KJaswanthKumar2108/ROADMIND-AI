"""Standalone CLI script to initialize DB and ingest NHAI source documents."""

from backend.app.database import SessionLocal
from backend.app.services.bootstrap import initialize_database_and_seed


def main():
    db = SessionLocal()
    try:
        proj = initialize_database_and_seed(db)
        print(f"Initialized project: {proj.code} ({proj.name})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
