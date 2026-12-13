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
import pandas as pd
import plotly.express as px
from src.analysis import prepare_monthly_data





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

    # --------------------------------------------------------
    #Define available countries
    # --------------------------------------------------------

    country_names = {
        "DE": "Germany",
        "FR": "France",
        "IT": "Italy",
        "ES": "Spain",
        "NL": "Netherlands",
        "U2": "Euro Area"
    }

    # --------------------------------------------------------
    #Define banking products
    # --------------------------------------------------------

    product_names = {
        "mortgage": "Mortgage Loans",
        "overnight_deposit": "Overnight Deposits",
        "term_deposit": "Term Deposits"
    }

    # --------------------------------------------------------
    #Create interactive filters
    # --------------------------------------------------------

    col1, col2 = st.columns(2)

    with col1:
        selected_country = st.selectbox(
            "Select Country",
            options=list(country_names.keys()),
            format_func=lambda x: country_names[x]
        )

    with col2:
        selected_product = st.selectbox(
            "Select Banking Product",
            options=list(product_names.keys()),
            format_func=lambda x: product_names[x]
        )

    # --------------------------------------------------------
    #Prepare monthly data
    # --------------------------------------------------------

    monthly_df = prepare_monthly_data(
        ecb_df=ecb_df,
        bank_df=bank_df
    )

    # --------------------------------------------------------
    #Filter selected country and product
    # --------------------------------------------------------

    filtered_df = monthly_df[
        (monthly_df["country"] == selected_country) &
        (monthly_df["product"] == selected_product)
    ].copy()

    # --------------------------------------------------------
    #Prepare data for Plotly
    # --------------------------------------------------------

    # Keep only months with an available ECB policy rate
    filtered_df = filtered_df.dropna(
        subset=["ecb_rate"]
    )

    # Sort observations chronologically
    filtered_df = filtered_df.sort_values("date")

    # Convert data from wide to long format
    plot_df = filtered_df.melt(
        id_vars=["date"],
        value_vars=["rate", "ecb_rate"],
        var_name="rate_type",
        value_name="interest_rate"
    )

    # Replace technical labels
    plot_df["rate_type"] = plot_df["rate_type"].map({
        "rate": "Bank Interest Rate",
        "ecb_rate": "ECB Deposit Facility Rate"
    })

    # --------------------------------------------------------
    #Create interactive line chart
    # --------------------------------------------------------

    fig = px.line(
        plot_df,
        x="date",
        y="interest_rate",
        color="rate_type",

        title=(
            f"ECB vs. {product_names[selected_product]} "
            f"- {country_names[selected_country]}"
        ),

        labels={
            "date": "Date",
            "interest_rate": "Interest Rate (%)",
            "rate_type": "Interest Rate Type"
        },

        color_discrete_map={
            "Bank Interest Rate": "#2563EB",
            "ECB Deposit Facility Rate": "#F97316"
        }
    )

    # Improve chart layout
    fig.update_layout(
        template="plotly_white",
        height=550,
        hovermode="x unified",
        legend_title="Interest Rate"
    )

    # Display chart
    st.plotly_chart(
        fig,
        width="stretch"
    )

    # --------------------------------------------------------
    #Display selected data
    # --------------------------------------------------------

    st.subheader("Selected Interest Rate Data")

    st.dataframe(
        filtered_df[
            ["date", "rate", "ecb_rate"]
        ].rename(
            columns={
                "date": "Date",
                "rate": "Bank Rate (%)",
                "ecb_rate": "ECB Rate (%)"
            }
        ),
        hide_index=True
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
