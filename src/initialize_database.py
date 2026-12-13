"""
Initialize the SQLite database when required.

This module ensures that the ECB dashboard can be started
without an existing local database.

If the database is missing or incomplete, the ECB data
ingestion pipeline is executed automatically.
"""

import sqlite3

from src.database import DB_PATH, create_database
from src.data_loader import load_all_data


def database_is_ready():
    """
    Check whether the SQLite database contains
    the required ECB and bank interest rate data.

    Returns
    -------
    bool
        True if both tables contain observations.
    """

    # Check whether the database file exists
    if not DB_PATH.is_file():
        return False

    try:
        # Open database in read-only mode
        with sqlite3.connect(
            f"file:{DB_PATH.as_posix()}?mode=ro",
            uri=True
        ) as connection:

            # Count ECB observations
            ecb_count = connection.execute(
                "SELECT COUNT(*) FROM ecb_rates"
            ).fetchone()[0]

            # Count bank observations
            bank_count = connection.execute(
                "SELECT COUNT(*) FROM bank_rates"
            ).fetchone()[0]

        # Both tables must contain data
        return ecb_count > 0 and bank_count > 0

    except sqlite3.Error:
        # Missing tables or invalid database
        return False


def initialize_database():
    """
    Initialize the database if required.
    """

    print("Checking SQLite database...")

    # Database already contains observations
    if database_is_ready():
        print("Database is ready.")
        return

    print("Database missing or incomplete.")

    # Ensure database and tables exist
    create_database()

    # Download ECB and bank interest rate data
    print("Downloading ECB data...")

    load_all_data()

    # Validate database after ingestion
    if not database_is_ready():
        raise RuntimeError(
            "Database initialization failed."
        )

    print("Database initialized successfully!")


if __name__ == "__main__":
    initialize_database()