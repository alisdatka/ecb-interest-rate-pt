from src.ecb_api import (
    fetch_ecb_deposit_rate,
    clean_ecb_data,
    fetch_all_bank_rates
)

from src.database import (
    create_database,
    save_ecb_rates,
    save_bank_rates
)


def load_all_data():
    """
    Download ECB data and store it in SQLite.
    """

    # Step 1: Create database and tables
    print("Creating database...")
    create_database()

    # Step 2: Download ECB deposit facility rates
    print("\nDownloading ECB policy rates...")

    raw_ecb = fetch_ecb_deposit_rate()

    clean_ecb = clean_ecb_data(raw_ecb)

    # Step 3: Save ECB policy rates
    save_ecb_rates(clean_ecb)

    # Step 4: Download bank interest rates
    print("\nDownloading bank interest rates...")

    bank_df = fetch_all_bank_rates()

    # Step 5: Save bank interest rates
    save_bank_rates(bank_df)

    print("\nData ingestion completed successfully!")


if __name__ == "__main__":
    load_all_data()