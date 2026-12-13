import pandas as pd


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