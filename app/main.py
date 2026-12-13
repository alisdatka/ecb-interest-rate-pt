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
from src.analysis import (
    prepare_monthly_data,
    calculate_pass_through
)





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

st.title("ECB Interest Rate Pass-Through")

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

    st.markdown(
        """
        Compare how strongly ECB interest rate changes
        were transmitted to retail bank interest rates
        across European countries.
        """
    )

    # --------------------------------------------------------
    #Define analysis periods
    # --------------------------------------------------------

    periods = {
        "Tightening (2022–2023)": {
            "start": "2022-06",
            "end": "2023-09"
        },
        "Easing (2023–2025)": {
            "start": "2023-09",
            "end": "2025-06"
        }
    }

    # --------------------------------------------------------
    #Define country and product labels
    # --------------------------------------------------------

    country_names = {
        "DE": "Germany",
        "FR": "France",
        "IT": "Italy",
        "ES": "Spain",
        "NL": "Netherlands",
        "U2": "Euro Area"
    }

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
        selected_period = st.selectbox(
            "Select ECB Policy Phase",
            options=list(periods.keys())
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
    #Calculate historical pass-through
    # --------------------------------------------------------

    start_month = periods[selected_period]["start"]
    end_month = periods[selected_period]["end"]

    pass_through_df = calculate_pass_through(
        df=monthly_df,
        start_month=start_month,
        end_month=end_month
    )

    # --------------------------------------------------------
    #Filter selected banking product
    # --------------------------------------------------------

    filtered_df = pass_through_df[
        pass_through_df["product"] == selected_product
    ].copy()

    # Add readable country names
    filtered_df["country_name"] = (
        filtered_df["country"].map(country_names)
    )

    # --------------------------------------------------------
    #Create interactive bar chart
    # --------------------------------------------------------

    fig = px.bar(
        filtered_df,

        x="country_name",
        y="pass_through_pct",

        color="country_name",

        text="pass_through_pct",

        title=(
            f"ECB Pass-Through: "
            f"{product_names[selected_product]} "
            f"- {selected_period}"
        ),

        labels={
            "country_name": "Country",
            "pass_through_pct": "Pass-Through (%)"
        },

        category_orders={
            "country_name": [
                "Germany",
                "France",
                "Italy",
                "Spain",
                "Netherlands",
                "Euro Area"
            ]
        }
    )

    # Display percentage labels
    fig.update_traces(
        texttemplate="%{text:.1f}%",
        textposition="outside"
    )

    # Add reference line for 100% pass-through
    fig.add_hline(
        y=100,
        line_dash="dash",
        line_color="gray",
        annotation_text="100% Reference"
    )

    # Improve chart layout
    fig.update_layout(
        template="plotly_white",
        height=550,
        showlegend=False,

        xaxis_title="Country",
        yaxis_title="Pass-Through (%)",

        margin=dict(
            l=60,
            r=40,
            t=90,
            b=70
        )
    )

    # Display chart
    st.plotly_chart(
        fig,
        width="stretch"
    )

    # --------------------------------------------------------
    #Display results table
    # --------------------------------------------------------

    st.subheader("Pass-Through Results")

    st.dataframe(
        filtered_df[
            [
                "country_name",
                "bank_change_pp",
                "ecb_change_pp",
                "pass_through_pct"
            ]
        ].rename(
            columns={
                "country_name": "Country",
                "bank_change_pp": "Bank Rate Change (pp)",
                "ecb_change_pp": "ECB Rate Change (pp)",
                "pass_through_pct": "Pass-Through (%)"
            }
        ).round(2),
        hide_index=True
    )

    # --------------------------------------------------------
    #Explain the calculation
    # --------------------------------------------------------

    st.info(
        "Pass-Through (%) = "
        "(Change in Bank Rate / Change in ECB Rate) × 100. "
        "The calculation compares the beginning and end "
        "of the selected policy phase."
    )

    st.caption(
        "This is a descriptive measure of historical "
        "interest rate changes, not a causal estimate."
    )

# ------------------------------------------------------------
#Display data source
# ------------------------------------------------------------

st.divider()

st.caption(
    "Data source: European Central Bank (ECB) Data Portal"
)
