import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.stats.stattools import durbin_watson
import numpy as np
import sqlite3
from src.database import DB_PATH


def load_ecb_rates() -> pd.DataFrame:
    """
    Load ECB deposit facility rates from SQLite.

    Returns
    -------
    pd.DataFrame
        ECB policy rate observations with columns:
        date, rate, series.
    """

    # Open SQLite connection
    with sqlite3.connect(DB_PATH) as connection:

        # Read ECB policy rates
        df = pd.read_sql_query(
            """
            SELECT date, rate, series
            FROM ecb_rates
            ORDER BY date
            """,
            connection,
            parse_dates=["date"]
        )

    return df


def load_bank_rates() -> pd.DataFrame:
    """
    Load retail bank interest rates from SQLite.

    Returns
    -------
    pd.DataFrame
        Bank interest rate observations with columns:
        date, rate, country, product.
    """

    # Open SQLite connection
    with sqlite3.connect(DB_PATH) as connection:

        # Read bank interest rates
        df = pd.read_sql_query(
            """
            SELECT date, rate, country, product
            FROM bank_rates
            ORDER BY country, product, date
            """,
            connection,
            parse_dates=["date"]
        )

    return df



def prepare_monthly_data(ecb_df, bank_df):
    """
    Prepare and merge monthly ECB and bank interest rate data.

    Parameters
    ----------
    ecb_df : pd.DataFrame ->  ECB deposit facility rate observations.

    bank_df : pd.DataFrame -> Monthly bank interest rate observations.

    Returns
    -------
    pd.DataFrame:Combined monthly interest rate data.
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
    merged_df : pd.DataFrame-> Combined monthly ECB and bank interest rate data.

    max_lag : int-> Maximum number of monthly ECB lags.

    Returns
    -------
    pd.DataFrame:Model-ready dataset containing monthly changes and lagged ECB interest rate changes.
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
    # Create autoregressive bank rate change feature
    # --------------------------------------------------------

    # Previous month's bank interest rate change
    df["bank_change_lag_1"] = (
        df.groupby(["country", "product"])["bank_change"]
        .shift(1)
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
        "bank_change",
        "bank_change_lag_1"
    ] + lag_columns

    model_ready = df.dropna(
        subset=required_columns
    ).copy()

    # Reset index
    model_ready = model_ready.reset_index(drop=True)

    return model_ready

#----------------------------------------------------------------------------------


def fit_extended_distributed_lag(
    df: pd.DataFrame,
    max_lag: int
):
    """
    Estimate an autoregressive distributed-lag model.

    The model explains monthly bank interest rate changes
    using:
    - Previous month's bank rate change
    - Current ECB interest rate change
    - Lagged ECB interest rate changes

    Parameters
    ----------
    df : pd.DataFrame-> Model-ready data for one country-product combination.

    max_lag : int-> Maximum number of ECB lags.

    Returns
    -------
    statsmodels regression result
        Fitted regression model.
    """

    # --------------------------------------------------------
    # Validate lag specification
    # --------------------------------------------------------

    if max_lag < 0:
        raise ValueError("max_lag must be non-negative.")

    # --------------------------------------------------------
    # Define explanatory variables
    # --------------------------------------------------------

    # Current and lagged ECB rate changes
    ecb_features = [
        f"ecb_lag_{lag}"
        for lag in range(max_lag + 1)
    ]

    # Include previous month's bank rate change
    features = [
        "bank_change_lag_1"
    ] + ecb_features

    # --------------------------------------------------------
    # Prepare regression data
    # --------------------------------------------------------

    # Select explanatory variables
    X = df[features].copy()

    # Add intercept
    X = sm.add_constant(
        X,
        has_constant="add"
    )

    # Select dependent variable
    y = df["bank_change"]

    # --------------------------------------------------------
    # Estimate regression
    # --------------------------------------------------------

    model = sm.OLS(y, X).fit()

    return model

#-------------------------------------------------------------------------------------------



#----------------------------------------------------------------------------------------------------
def compare_distributed_lag_models(
    df: pd.DataFrame,
    lag_options=(3, 6, 9, 12)
):
    """
    Compare autoregressive distributed-lag models.

    For each country-product combination, several
    ECB lag specifications are estimated.

    Parameters
    ----------
    df : pd.DataFrame
        Model-ready dataset containing:
        - country
        - product
        - bank_change
        - bank_change_lag_1
        - ECB lag features

    lag_options : Maximum ECB lag lengths to compare.

    Returns
    -------
    comparison_df : pd.DataFrame
        Model evaluation metrics.

    fitted_models : dict
        Fitted regression models indexed by
        (country, product, max_lag).
    """

    # Store evaluation results
    results = []

    # Store fitted models
    fitted_models = {}

    # Group observations by country and product
    for (country, product), group in df.groupby(
        ["country", "product"]
    ):

        # Sort observations chronologically
        group = group.sort_values("month")

        # Estimate models with different lag lengths
        for lag in lag_options:

            # Fit regression model
            model = fit_extended_distributed_lag(
                df=group,
                max_lag=lag
            )

            # Store fitted model
            fitted_models[(country, product, lag)] = model

            # Store evaluation metrics
            results.append({
                "country": country,
                "product": product,
                "max_lag": lag,
                "n_observations": int(model.nobs),
                "aic": model.aic,
                "bic": model.bic,
                "adjusted_r2": model.rsquared_adj
            })

    # Convert results into a DataFrame
    comparison_df = pd.DataFrame(results)

    # Sort results
    comparison_df = comparison_df.sort_values(
        ["country", "product", "max_lag"]
    ).reset_index(drop=True)

    return comparison_df, fitted_models
#----------------------------------------------------------------------------



#---------------------------------------------------------------------------
def select_best_models(
    comparison_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Select the preferred distributed-lag model
    for each country-product combination using BIC.

    Parameters
    ----------
    comparison_df : pd.DataFrame
        Model comparison results containing:
        - country
        - product
        - max_lag
        - aic
        - bic
        - adjusted_r2
        - n_observations

    Returns
    -------
    pd.DataFrame-> Preferred model specification for each country-product combination.
    """

    # --------------------------------------------------------
    #Validate input data
    # --------------------------------------------------------

    required_columns = [
        "country",
        "product",
        "max_lag",
        "bic"
    ]

    # Check whether all required columns exist
    missing_columns = [
        column
        for column in required_columns
        if column not in comparison_df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Check for missing BIC values
    if comparison_df["bic"].isna().any():
        raise ValueError(
            "Model comparison contains missing BIC values."
        )

    # --------------------------------------------------------
    #Sort models by BIC
    # --------------------------------------------------------

    sorted_models = comparison_df.sort_values(
        ["country", "product", "bic", "max_lag"]
    )

    # --------------------------------------------------------
    #Select lowest-BIC model
    # --------------------------------------------------------

    best_models = (
        sorted_models
        .groupby(["country", "product"], as_index=False)
        .first()
    )

    # --------------------------------------------------------
    #Sort and reset index
    # --------------------------------------------------------

    best_models = best_models.sort_values(
        ["country", "product"]
    ).reset_index(drop=True)

    return best_models
#-------------------------------------------------------------------------------------



#------------------------------------------------------------------------------------
def evaluate_model_diagnostics(
    best_models_df: pd.DataFrame,
    fitted_models: dict,
    alpha: float = 0.05
) -> pd.DataFrame:
    """
    Evaluate residual autocorrelation for preferred models.

    Parameters
    ----------
    best_models_df : pd.DataFrame: Preferred model specifications selected using BIC.

    fitted_models : dict
        Fitted regression models indexed by:
        (country, product, max_lag).

    alpha : float
        Significance level for Ljung-Box tests.

    Returns
    -------
    pd.DataFrame
        Residual diagnostic results for each
        country-product combination.
    """

    # Store diagnostic results
    results = []

    # Loop through preferred models
    for row in best_models_df.itertuples(index=False):

        # Extract model identifiers
        country = row.country
        product = row.product
        max_lag = int(row.max_lag)

        # Retrieve fitted model
        model = fitted_models[
            (country, product, max_lag)
        ]

        # Extract residuals
        residuals = model.resid

        # Calculate Durbin-Watson statistic
        dw_stat = durbin_watson(residuals)

        # Perform Ljung-Box tests
        ljung_box = acorr_ljungbox(
            residuals,
            lags=[6, 12],
            return_df=True
        )

        # Extract p-values
        p_value_6 = ljung_box.loc[6, "lb_pvalue"]
        p_value_12 = ljung_box.loc[12, "lb_pvalue"]

        # Check residual autocorrelation
        no_significant_autocorrelation = (
            (p_value_6 >= alpha) and
            (p_value_12 >= alpha)
        )

        # Store diagnostic results
        results.append({
            "country": country,
            "product": product,
            "max_lag": max_lag,
            "durbin_watson": dw_stat,
            "ljung_box_p6": p_value_6,
            "ljung_box_p12": p_value_12,
            "no_significant_autocorrelation":
                no_significant_autocorrelation
        })

    # Convert results to DataFrame
    diagnostics_df = pd.DataFrame(results)

    # Sort results
    diagnostics_df = diagnostics_df.sort_values(
        ["country", "product"]
    ).reset_index(drop=True)

    return diagnostics_df
#----------------------------------------------------------------------------------


#-----------------------------------------------------------------------------------
def calculate_long_run_pass_through(
    best_models_df: pd.DataFrame,
    fitted_models: dict
) -> pd.DataFrame:
    """
    Calculate theoretical long-run cumulative pass-through.

    Parameters
    ----------
    best_models_df : pd.DataFrame
        Preferred model specifications selected using BIC.

    fitted_models : dict
        Fitted regression models indexed by:
        (country, product, max_lag).

    Returns
    -------
    pd.DataFrame
        Long-run cumulative pass-through estimates
        for each country-product combination.
    """

    # Store calculation results
    results = []

    # Loop through all preferred models
    for row in best_models_df.itertuples(index=False):

        # Extract model identifiers
        country = row.country
        product = row.product
        max_lag = int(row.max_lag)

        # Retrieve fitted model
        model = fitted_models[
            (country, product, max_lag)
        ]

        # Extract autoregressive coefficient
        phi = float(
            model.params["bank_change_lag_1"]
        )

        # Extract ECB lag coefficients
        beta_coefficients = [
            float(model.params[f"ecb_lag_{lag}"])
            for lag in range(max_lag + 1)
        ]

        # Calculate sum of ECB coefficients
        beta_sum = sum(beta_coefficients)

        # Check stability
        is_stable = abs(phi) < 1

        # Calculate long-run response
        if is_stable:

            long_run_response = beta_sum / (1 - phi)

            long_run_pass_through_pct = (
                long_run_response * 100
            )

        else:

            # Do not calculate long-run response
            # for unstable autoregressive dynamics
            long_run_pass_through_pct = np.nan

        # Store results
        results.append({
            "country": country,
            "product": product,
            "max_lag": max_lag,
            "phi": phi,
            "beta_sum": beta_sum,
            "is_stable": is_stable,
            "long_run_pass_through_pct":
                long_run_pass_through_pct
        })

    # Convert results to DataFrame
    long_run_df = pd.DataFrame(results)

    # Sort results
    long_run_df = long_run_df.sort_values(
        ["country", "product"]
    ).reset_index(drop=True)

    return long_run_df
#-------------------------------------------------------------------------



#------------------------------------------------------------------------------
def calculate_dynamic_pass_through(
    best_models_df: pd.DataFrame,
    fitted_models: dict,
    horizon: int = 12
) -> pd.DataFrame:
    """
    Simulate dynamic ECB interest rate pass-through.

    For each selected autoregressive distributed-lag model,
    calculate the monthly and cumulative response to a
    hypothetical one-percentage-point ECB rate change.

    Parameters
    ----------
    best_models_df : pd.DataFrame
        Preferred model specifications selected using BIC.

    fitted_models : dict
        Fitted regression models indexed by:
        (country, product, max_lag).

    horizon : int
        Final simulation month, starting at month zero.

    Returns
    -------
    pd.DataFrame
        Monthly and cumulative model-implied responses.
    """

    # Validate simulation horizon
    if not isinstance(horizon, int) or horizon < 0:
        raise ValueError(
            "horizon must be a non-negative integer."
        )

    # Store simulated responses
    results = []

    # Loop through preferred models
    for row in best_models_df.itertuples(index=False):

        # Extract model identifiers
        country = row.country
        product = row.product
        max_lag = int(row.max_lag)

        # Retrieve fitted regression model
        model = fitted_models[
            (country, product, max_lag)
        ]

        # Extract autoregressive coefficient
        phi = float(
            model.params["bank_change_lag_1"]
        )

        # Skip models with unstable autoregressive dynamics
        if not np.isfinite(phi) or abs(phi) >= 1:
            continue

        # Extract ECB lag coefficients
        beta = [
            float(model.params[f"ecb_lag_{lag}"])
            for lag in range(max_lag + 1)
        ]

        # Initialize previous and cumulative responses
        previous_response = 0.0
        cumulative_response = 0.0

        # Simulate monthly responses
        for month in range(horizon + 1):

            # Direct ECB contribution in the current month
            direct_effect = (
                beta[month]
                if month < len(beta)
                else 0.0
            )

            # Include autoregressive propagation
            monthly_response = (
                direct_effect + phi * previous_response
            )

            # Update cumulative response
            cumulative_response += monthly_response

            # Store simulation results
            results.append({
                "country": country,
                "product": product,
                "max_lag": max_lag,
                "month": month,
                "monthly_response": monthly_response,
                "cumulative_pass_through_pct":
                    cumulative_response * 100
            })

            # Update previous response
            previous_response = monthly_response

    # Convert results into a DataFrame
    dynamic_df = pd.DataFrame(
        results,
        columns=[
            "country",
            "product",
            "max_lag",
            "month",
            "monthly_response",
            "cumulative_pass_through_pct"
        ]
    )

    # Sort observations
    if not dynamic_df.empty:
        dynamic_df = dynamic_df.sort_values(
            ["country", "product", "month"]
        ).reset_index(drop=True)

    return dynamic_df
#-----------------------------------------------------------------------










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
    pd.DataFrame: Pass-through results by country and product.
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