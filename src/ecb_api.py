import requests
import pandas as pd
from io import StringIO

# URL of the ECB Data Portal API
ECB_URL = "https://data-api.ecb.europa.eu/service/data"


# Countries and regions
COUNTRIES = {
    "DE": "Germany",
    "FR": "France",
    "IT": "Italy",
    "ES": "Spain",
    "NL": "Netherlands",
    "U2": "Euro Area"
}

# ECB bank interest rate series
BANK_PRODUCTS = {
    "mortgage": "B.A2C.A.R.A.2250.EUR.N",
    "overnight_deposit": "B.L21.A.R.A.2250.EUR.N",
    "term_deposit": "B.L22.F.R.A.2250.EUR.N"
}



#---------------------------------------------------------------------------
def fetch_ecb_deposit_rate():
    """
    Fetch historical ECB deposit facility rates.

    Returns:
        pandas.DataFrame: Historical ECB interest rate data.
    """

    # ECB deposit facility rate series
    series_key = "B.U2.EUR.4F.KR.DFR.LEV"

    # Build the API endpoint
    url = f"{ECB_URL}/FM/{series_key}"

    # Define API parameters
    params = {
        "format": "csvdata",
        "detail": "dataonly",
        "startPeriod": "2019-01-01"
    }

    # Send HTTP GET request
    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    # Raise an exception if the request fails
    response.raise_for_status()

    # Convert CSV response into a pandas DataFrame
    df = pd.read_csv(StringIO(response.text))

    return df
#---------------------------------------------------------------------------



#---------------------------------------------------------------------------
def clean_ecb_data(df):
    """
    Wrangling the ECB data.

    Parameters:
        df (pd.DataFrame): Raw ECB data.

    Returns:
        pd.DataFrame: Cleaned ECB data.
    """

    # Select relevant columns
    df = df[["TIME_PERIOD", "OBS_VALUE"]].copy()

    # Rename columns
    df = df.rename(columns={
        "TIME_PERIOD": "date",
        "OBS_VALUE": "rate"
    })

    # Convert date column to datetime
    df["date"] = pd.to_datetime(df["date"])

    # Convert interest rates to numeric values
    df["rate"] = pd.to_numeric(
        df["rate"],
        errors="coerce"
    )

    # Remove rows with missing values
    df = df.dropna(subset=["date", "rate"])

    # Sort observations chronologically
    df = df.sort_values("date")

    # Add series identifier
    df["series"] = "ECB Deposit Facility Rate"

    # Reset index
    df = df.reset_index(drop=True)

    return df
#---------------------------------------------------------------------------


#---------------------------------------------------------------------------
def fetch_bank_rates(country, product):
    """
    Fetch bank interest rates from the ECB API.

    Parameters:
        country (str): Country code, e.g. DE
        product (str): Bank product, e.g. mortgage

    Returns:
        pd.DataFrame: Cleaned bank interest rate data.
    """

    # Validate country and product
    if country not in COUNTRIES:
        raise ValueError(f"Unknown country: {country}")

    if product not in BANK_PRODUCTS:
        raise ValueError(f"Unknown product: {product}")

    # Get product series key
    product_key = BANK_PRODUCTS[product]

    # Build complete MIR series key
    series_key = f"M.{country}.{product_key}"

    # Build API URL
    url = f"{ECB_URL}/MIR/{series_key}"

    # Define request parameters
    params = {
        "format": "csvdata",
        "detail": "dataonly",
        "startPeriod": "2019-01"
    }

    # Request data from ECB
    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    # Check for HTTP errors
    response.raise_for_status()

    # Convert CSV response to DataFrame
    df = pd.read_csv(StringIO(response.text))

    # Select relevant columns
    df = df[["TIME_PERIOD", "OBS_VALUE"]].copy()

    # Rename columns
    df = df.rename(columns={
        "TIME_PERIOD": "date",
        "OBS_VALUE": "rate"
    })

    # Convert data types
    df["date"] = pd.to_datetime(df["date"])

    df["rate"] = pd.to_numeric(
        df["rate"],
        errors="coerce"
    )

    # Remove missing observations
    df = df.dropna(subset=["date", "rate"])

    # Add country and product information
    df["country"] = country
    df["product"] = product

    # Sort by date
    df = df.sort_values("date").reset_index(drop=True)

    return df

#---------------------------------------------------------------------------




#---------------------------------------------------------------------------
def fetch_all_bank_rates():
    """
    Fetch bank interest rates for all countries
    and all banking products.

    Returns:
        pd.DataFrame: Combined bank interest rate data.
    """

    # List to store individual DataFrames
    all_data = []

    # Loop through all countries
    for country in COUNTRIES:

        # Loop through all bank products
        for product in BANK_PRODUCTS:

            print(
                f"Downloading: {country} - {product}"
            )

            # Fetch data from ECB API
            df = fetch_bank_rates(
                country=country,
                product=product
            )

            # Add DataFrame to list
            all_data.append(df)

    # Combine all DataFrames into one
    combined_df = pd.concat(
        all_data,
        ignore_index=True
    )

    # Sort data
    combined_df = combined_df.sort_values(
        ["country", "product", "date"]
    )

    # Reset index
    combined_df = combined_df.reset_index(drop=True)

    return combined_df
#------------------------------------------------------------------------------










if __name__ == "__main__":

    # Download all bank interest rate data
    bank_df = fetch_all_bank_rates()

    print("\nFirst 5 observations:")
    print(bank_df.head())

    print("\nLast 5 observations:")
    print(bank_df.tail())

    print("\nDataset shape:")
    print(bank_df.shape)

    print("\nCountries:")
    print(bank_df["country"].unique())

    print("\nBank products:")
    print(bank_df["product"].unique())

    print("\nNumber of observations per country and product:")
    print(
        bank_df.groupby(
            ["country", "product"]
        ).size()
    )