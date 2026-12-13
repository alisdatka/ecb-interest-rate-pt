import pandas as pd

def prepare_monthly_data(ecb_df, bank_df):
    """
    Prepare and merge monthly ECB and bank interest rate data.

    Parameters
    ----------
    ecb_df : pd.DataFrame
        ECB deposit facility rate observations.

    bank_df : pd.DataFrame
        Monthly bank interest rate observations.

    Returns
    -------
    pd.DataFrame
        Combined monthly interest rate data.
    """

    # --------------------------------------------------------
    #Prepare ECB policy rate data
    # --------------------------------------------------------

    # Create a copy to avoid modifying original data
    ecb = ecb_df.copy()

    # Sort ECB observations chronologically
    ecb = ecb.sort_values("date")

    # Use observation date as index
    ecb = ecb.set_index("date")

    # Create monthly dates
    monthly_dates = pd.date_range(
        start=ecb.index.min() + pd.offsets.MonthEnd(0),
        end=bank_df["date"].max() + pd.offsets.MonthEnd(0),
        freq="ME"
    )

    # Forward-fill ECB policy rates to month-end dates
    ecb_monthly = (
        ecb[["rate"]]
        .reindex(ecb.index.union(monthly_dates))
        .sort_index()
        .ffill()
        .loc[monthly_dates]
    )

    # Rename ECB interest rate column
    ecb_monthly = ecb_monthly.rename(
        columns={"rate": "ecb_rate"}
    )

    # Convert index back to a column
    ecb_monthly = ecb_monthly.reset_index()

    # Rename date column
    ecb_monthly = ecb_monthly.rename(
        columns={"index": "date"}
    )

    # Create monthly period identifier
    ecb_monthly["month"] = (
        ecb_monthly["date"].dt.to_period("M")
    )

    # --------------------------------------------------------
    # Prepare bank interest rate data
    # --------------------------------------------------------

    # Create a copy
    bank_monthly = bank_df.copy()

    # Create monthly period identifier
    bank_monthly["month"] = (
        bank_monthly["date"].dt.to_period("M")
    )

    # --------------------------------------------------------
    #Merge ECB and bank interest rates
    # --------------------------------------------------------

    merged = pd.merge(
        bank_monthly,
        ecb_monthly[["month", "ecb_rate"]],
        on="month",
        how="left",
        validate="many_to_one"
    )

    return merged

#----------------------------------------------------------------------------------------------------------------------

def prepare_model_data(
    merged_df: pd.DataFrame,
    max_lag: int = 12
) -> pd.DataFrame:
    """
    Prepare monthly interest rate changes and ECB lag features
    for distributed-lag regression models.

    Parameters
    ----------
    merged_df : pd.DataFrame
        Combined monthly ECB and bank interest rate data.

    max_lag : int
        Maximum number of monthly ECB lags.

    Returns
    -------
    pd.DataFrame
        Model-ready dataset containing monthly changes
        and lagged ECB interest rate changes.
    """

    # --------------------------------------------------------
    # Validate input
    # --------------------------------------------------------

    if max_lag < 0:
        raise ValueError("max_lag must be non-negative.")

    # Create a copy to preserve the original DataFrame
    df = merged_df.copy()

    # Sort observations chronologically
    df = df.sort_values(
        ["country", "product", "month"]
    )

    # --------------------------------------------------------
    # Calculate monthly bank rate changes
    # --------------------------------------------------------

    # Calculate differences separately for each combination
    df["bank_change"] = (
        df.groupby(["country", "product"])["rate"]
        .diff()
    )

    # --------------------------------------------------------
    #Calculate monthly ECB rate changes
    # --------------------------------------------------------

    # Extract one ECB observation per month
    ecb = (
        df[["month", "ecb_rate"]]
        .drop_duplicates(subset=["month"])
        .sort_values("month")
        .reset_index(drop=True)
    )

    # Calculate monthly ECB interest rate changes
    ecb["ecb_change"] = ecb["ecb_rate"].diff()

    # --------------------------------------------------------
    #Create ECB lag features
    # --------------------------------------------------------

    for lag in range(max_lag + 1):

        ecb[f"ecb_lag_{lag}"] = (
            ecb["ecb_change"].shift(lag)
        )

    # --------------------------------------------------------
    #Merge ECB lag features with bank data
    # --------------------------------------------------------

    lag_columns = [
        f"ecb_lag_{lag}"
        for lag in range(max_lag + 1)
    ]

    df = df.merge(
        ecb[["month"] + lag_columns],
        on="month",
        how="left",
        validate="many_to_one"
    )

    # --------------------------------------------------------
    #Remove incomplete model observations
    # --------------------------------------------------------

    required_columns = [
        "bank_change"
    ] + lag_columns

    model_ready = df.dropna(
        subset=required_columns
    ).copy()

    # Reset index
    model_ready = model_ready.reset_index(drop=True)

    return model_ready

#----------------------------------------------------------------------------------













def calculate_pass_through(df, start_month, end_month):
    """
    Calculate historical ECB interest rate pass-through.

    Parameters
    ----------
    df : pd.DataFrame
        Monthly ECB and bank interest rate data.
    start_month : str
        Start month in YYYY-MM format.
    end_month : str
        End month in YYYY-MM format.

    Returns
    -------
    pd.DataFrame
        Pass-through results by country and product.
    """

    start = pd.Period(start_month, freq="M")
    end = pd.Period(end_month, freq="M")

    if start >= end:
        raise ValueError("Start month must be before end month.")

    results = []

    # Calculate pass-through separately for each combination
    for (country, product), group in df.groupby(
        ["country", "product"]
    ):

        start_data = group[group["month"] == start]
        end_data = group[group["month"] == end]

        # Both endpoint observations must exist exactly once
        if len(start_data) != 1 or len(end_data) != 1:
            continue

        bank_change = (
            end_data["rate"].iloc[0]
            - start_data["rate"].iloc[0]
        )

        ecb_change = (
            end_data["ecb_rate"].iloc[0]
            - start_data["ecb_rate"].iloc[0]
        )

        # Avoid missing values and division by zero
        if (
            pd.isna(bank_change)
            or pd.isna(ecb_change)
            or abs(ecb_change) < 1e-10
        ):
            continue

        results.append({
            "country": country,
            "product": product,
            "bank_change_pp": bank_change,
            "ecb_change_pp": ecb_change,
            "pass_through_pct": (
                bank_change / ecb_change
            ) * 100
        })

    return pd.DataFrame(results)