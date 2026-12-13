"""
ECB Interest Rate Pass-Through Dashboard

Main entry point for the Streamlit application.

The dashboard will provide:
1. Interest rate trends
2. Country comparisons
"""

import streamlit as st

import sys
from pathlib import Path

# Locate the project root directory
PROJECT_DIR = Path(__file__).resolve().parent.parent

# Make the src package importable when Streamlit starts
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

# Import existing database reading functions
from src.analysis import load_ecb_rates, load_bank_rates



# ------------------------------------------------------------
# Load ECB and bank interest rate data from SQLite
# ------------------------------------------------------------

#Cache validity period: 3600 Seconds
@st.cache_data(ttl=3600)
def load_dashboard_data():
    """
    Load ECB and bank interest rates from SQLite.

    Returns
    -------
    tuple
        ECB policy rate DataFrame and bank rate DataFrame.
    """

    # Load ECB deposit facility rates
    ecb_df = load_ecb_rates()

    # Load monthly bank interest rates
    bank_df = load_bank_rates()

    return ecb_df, bank_df





# ------------------------------------------------------------
#Configure Streamlit page
# ------------------------------------------------------------

st.set_page_config(
    page_title="ECB Interest Rate Pass-Through",
    page_icon="📊",
    layout="wide"
)


# ------------------------------------------------------------
# Display dashboard title
# ------------------------------------------------------------

st.title("ECB Interest Rate Pass-Through Dashboard")

st.markdown(
    """
    This dashboard analyzes how changes in the European
    Central Bank's deposit facility rate are transmitted
    to retail bank interest rates across European countries.

    The analysis covers mortgage loans, overnight deposits,
    and term deposits.
    """
)

# ------------------------------------------------------------
# Load data from SQLite
# ------------------------------------------------------------

try:
    ecb_df, bank_df = load_dashboard_data()

except Exception as error:
    st.error("Unable to load interest rate data from SQLite.")
    st.exception(error)
    st.stop()


# ------------------------------------------------------------
# Display data overview
# ------------------------------------------------------------

st.subheader("Data Overview")

# Create three columns
col1, col2, col3 = st.columns(3)

# Number of ECB observations
with col1:
    st.metric(
        label="ECB Policy Rate Observations",
        value=len(ecb_df)
    )

# Number of bank observations
with col2:
    st.metric(
        label="Bank Interest Rate Observations",
        value=len(bank_df)
    )

# Number of country-product combinations
with col3:
    combinations = (
        bank_df[["country", "product"]]
        .drop_duplicates()
        .shape[0]
    )

    st.metric(
        label="Country-Product Combinations",
        value=combinations
    )

# Display latest observation dates
st.caption(
    f"Latest ECB observation: "
    f"{ecb_df['date'].max():%Y-%m-%d}"
)

st.caption(
    f"Latest bank observation: "
    f"{bank_df['date'].max():%Y-%m-%d}"
)

# ------------------------------------------------------------
#Create navigation
# ------------------------------------------------------------

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Select a view",
    [
        "Interest Rate Trends",
        "Country Comparison"
    ]
)


# ------------------------------------------------------------
#Display selected page
# ------------------------------------------------------------

if page == "Interest Rate Trends":

    st.header("Interest Rate Trends")

    st.info(
        "Historical ECB and bank interest rate trends "
        "will be displayed here."
    )

elif page == "Country Comparison":

    st.header("Country Comparison")

    st.info(
        "Cross-country interest rate pass-through "
        "results will be displayed here."
    )


# ------------------------------------------------------------
#Display data source
# ------------------------------------------------------------

st.divider()

st.caption(
    "Data source: European Central Bank (ECB) Data Portal"
)
