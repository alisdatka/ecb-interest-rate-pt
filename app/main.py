"""
ECB Interest Rate Pass-Through Dashboard

Main entry point for the Streamlit application.

The dashboard will provide:
1. Interest rate trends
2. Country comparisons
"""

import streamlit as st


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
