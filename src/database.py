import sqlite3
from pathlib import Path
import pandas as pd


# Project root directory: 
BASE_DIR = Path(__file__).resolve().parent.parent

# Database directory
DATA_DIR = BASE_DIR / "data"

# Database file
DB_PATH = DATA_DIR / "ecb_rates.db"




#------------------------------------------------------------------------
def create_database():
    """
    Create SQLite database and required tables.
    """

    # Ensure data directory exists
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Connect to SQLite database
    connection = sqlite3.connect(DB_PATH)

    # Create cursor to execute SQL commands
    cursor = connection.cursor()

    # Create table for ECB policy rates
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ecb_rates (
            date TEXT PRIMARY KEY,
            rate REAL NOT NULL,
            series TEXT NOT NULL
        )
    """)

    # Create table for bank interest rates
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bank_rates (
            date TEXT NOT NULL,
            rate REAL NOT NULL,
            country TEXT NOT NULL,
            product TEXT NOT NULL,
            PRIMARY KEY (date, country, product)
        )
    """)

    # Save changes
    connection.commit()

    # Close database connection
    connection.close()

    print(f"Database created successfully: {DB_PATH}")
#---------------------------------------------------------------------------------


#----------------------------------------------------------------------------------
def save_ecb_rates(df: pd.DataFrame):
    """
    Save ECB deposit facility rates to SQLite.

    Parameters:
        df: Cleaned ECB interest rate DataFrame.
    """

    # Connect to database
    connection = sqlite3.connect(DB_PATH)

    # Prepare observations for insertion
    records = [
        (
            row.date.strftime("%Y-%m-%d"),
            float(row.rate),
            row.series
        )
        for row in df.itertuples(index=False)
    ]

    # Insert observations into database
    connection.executemany(
        """
        INSERT OR REPLACE INTO ecb_rates
        (date, rate, series)
        VALUES (?, ?, ?)
        """,
        records
    )

    # Save changes
    connection.commit()

    # Close connection
    connection.close()

    print(f"Saved {len(records)} ECB rate observations.")
#-----------------------------------------------------------------------------------


#-----------------------------------------------------------------------------------
def save_bank_rates(df: pd.DataFrame):
    """
    Save bank interest rates to SQLite.

    Parameters:
        df: Bank interest rate DataFrame.
    """

    # Connect to database
    connection = sqlite3.connect(DB_PATH)

    # Prepare observations
    records = [
        (
            row.date.strftime("%Y-%m-%d"),
            float(row.rate),
            row.country,
            row.product
        )
        for row in df.itertuples(index=False)
    ]

    # Insert observations
    connection.executemany(
        """
        INSERT OR REPLACE INTO bank_rates
        (date, rate, country, product)
        VALUES (?, ?, ?, ?)
        """,
        records
    )

    # Save changes
    connection.commit()

    # Close connection
    connection.close()

    print(f"Saved {len(records)} bank rate observations.")
#-------------------------------------------------------------------------------------

def check_database():
    """
    Check stored ECB and bank interest rate data.
    """

    # Connect to SQLite database
    connection = sqlite3.connect(DB_PATH)

    try:
        # Count ECB policy rate observations
        ecb_count = pd.read_sql_query(
            "SELECT COUNT(*) AS count FROM ecb_rates",
            connection
        )

        # Count bank rate observations
        bank_count = pd.read_sql_query(
            "SELECT COUNT(*) AS count FROM bank_rates",
            connection
        )

        # Count observations by country and product
        bank_summary = pd.read_sql_query(
            """
            SELECT
                country,
                product,
                COUNT(*) AS observations,
                MIN(date) AS first_date,
                MAX(date) AS latest_date
            FROM bank_rates
            GROUP BY country, product
            ORDER BY country, product
            """,
            connection
        )

        # Get latest ECB policy rate
        latest_ecb = pd.read_sql_query(
            """
            SELECT date, rate
            FROM ecb_rates
            ORDER BY date DESC
            LIMIT 1
            """,
            connection
        )

        print("\n=== DATABASE VALIDATION ===")

        print("\nECB observations:")
        print(ecb_count)

        print("\nBank observations:")
        print(bank_count)

        print("\nBank observations by country and product:")
        print(bank_summary.to_string(index=False))

        print("\nLatest ECB policy rate:")
        print(latest_ecb.to_string(index=False))

    finally:
        # Always close the database connection
        connection.close()











if __name__ == "__main__":
    # Ensure database and tables exist
    create_database()

    # Validate stored observations
    check_database()