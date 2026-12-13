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
    load_ecb_rates,
    load_bank_rates,
    prepare_monthly_data,
    prepare_model_data,
    calculate_pass_through,
    compare_distributed_lag_models,
    select_best_models,
    calculate_dynamic_pass_through,
    evaluate_model_diagnostics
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
# Calculate and cache all dynamic model results
# ------------------------------------------------------------

@st.cache_data(ttl=3600)
def load_model_results():
    """
    Estimate distributed-lag models once and return
    dynamic responses and model diagnostics.

    Returns
    -------
    tuple
        dynamic_df:
            Model-implied cumulative responses.

        model_info:
            Selected model metrics and residual diagnostics.
    """

    # Step 1: Load ECB and bank interest rate data
    ecb_df, bank_df = load_dashboard_data()

    # Step 2: Prepare monthly data
    monthly_df = prepare_monthly_data(
        ecb_df=ecb_df,
        bank_df=bank_df
    )

    # Step 3: Create model-ready dataset
    model_ready = prepare_model_data(
        merged_df=monthly_df,
        max_lag=12
    )

    # Step 4: Estimate candidate models
    comparison_df, fitted_models = (
        compare_distributed_lag_models(
            df=model_ready,
            lag_options=(3, 6, 9, 12)
        )
    )

    # Step 5: Select preferred models using BIC
    best_models_df = select_best_models(
        comparison_df=comparison_df
    )

    # Step 6: Calculate dynamic responses
    dynamic_df = calculate_dynamic_pass_through(
        best_models_df=best_models_df,
        fitted_models=fitted_models,
        horizon=12
    )

    # Step 7: Evaluate residual diagnostics
    diagnostics_df = evaluate_model_diagnostics(
        best_models_df=best_models_df,
        fitted_models=fitted_models
    )

    # Step 8: Combine model metrics and diagnostics
    model_info = best_models_df.merge(
        diagnostics_df[
            [
                "country",
                "product",
                "durbin_watson",
                "ljung_box_p6",
                "ljung_box_p12",
                "no_significant_autocorrelation"
            ]
        ],
        on=["country", "product"],
        how="left",
        validate="one_to_one"
    )

    return dynamic_df, model_info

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
# Dashboard navigation
# ------------------------------------------------------------

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Select a view",
    [
        "Interest Rate Trends",
        "Country Comparison",
        "Dynamic Pass-Through"
    ],
    key="dashboard_navigation"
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
        # --------------------------------------------------------
    #Compare all banking products
    # --------------------------------------------------------

    st.divider()

    st.subheader("Pass-Through Across Banking Products")

    st.markdown(
        """
        This chart compares the historical interest rate
        pass-through across all countries and banking products
        during the selected ECB policy phase.
        """
    )

    # Create a copy of the complete pass-through results
    all_products_df = pass_through_df.copy()

    # Add readable country names
    all_products_df["country_name"] = (
        all_products_df["country"].map(country_names)
    )

    # Add readable banking product names
    all_products_df["product_name"] = (
        all_products_df["product"].map(product_names)
    )

    # Create grouped bar chart
    fig_products = px.bar(
        all_products_df,
        x="country_name",
        y="pass_through_pct",
        color="product_name",
        barmode="group",
        text="pass_through_pct",

        title=(
            f"Interest Rate Pass-Through by Country and Product "
            f"- {selected_period}"
        ),

        labels={
            "country_name": "Country",
            "pass_through_pct": "Pass-Through (%)",
            "product_name": "Banking Product"
        },

        category_orders={
            "country_name": [
                "Germany",
                "France",
                "Italy",
                "Spain",
                "Netherlands",
                "Euro Area"
            ],
            "product_name": [
                "Mortgage Loans",
                "Overnight Deposits",
                "Term Deposits"
            ]
        },

        color_discrete_map={
            "Mortgage Loans": "#2563EB",
            "Overnight Deposits": "#F97316",
            "Term Deposits": "#16A34A"
        }
    )

    # Display percentage labels
    fig_products.update_traces(
        texttemplate="%{text:.1f}%",
        textposition="outside"
    )

    # Add reference line
    fig_products.add_hline(
        y=100,
        line_dash="dash",
        line_color="gray",
        annotation_text="100% Reference"
    )

    # Improve layout
    fig_products.update_layout(
        template="plotly_white",
        height=600,
        legend_title="Banking Product",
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
        fig_products,
        width="stretch"
    )

#------------------------------------------------------------------

# ============================================================
#Dynamic Interest Rate Pass-Through
# ============================================================
elif page == "Dynamic Pass-Through":

    st.header("Dynamic Interest Rate Pass-Through")

    st.markdown(
        """
        Explore how retail bank interest rates respond over time
        to a hypothetical one-percentage-point ECB rate change.

        The results are based on autoregressive distributed-lag
        models selected using the Bayesian Information Criterion.
        """
        )

        # ------------------------------------------------------------
        #Define country and product labels
        # ------------------------------------------------------------

    dynamic_countries = {
        "DE": "Germany",
        "FR": "France",
        "IT": "Italy",
        "ES": "Spain",
        "NL": "Netherlands",
        "U2": "Euro Area"
    }

    dynamic_products = {
        "mortgage": "Mortgage Loans",
        "overnight_deposit": "Overnight Deposits",
        "term_deposit": "Term Deposits"
    }

    # ------------------------------------------------------------
    #Create filters
    # ------------------------------------------------------------

    col1, col2 = st.columns(2)

    with col1:
        dynamic_country = st.selectbox(
            "Select Country for Dynamic Analysis",
            options=list(dynamic_countries.keys()),
            format_func=lambda x: dynamic_countries[x],
            key="dynamic_country"
        )

    with col2:
        dynamic_product = st.selectbox(
            "Select Product for Dynamic Analysis",
            options=list(dynamic_products.keys()),
            format_func=lambda x: dynamic_products[x],
            key="dynamic_product"
        )

    # ------------------------------------------------------------
    #Load model results
    # ------------------------------------------------------------

    try:
        dynamic_data, model_info = load_model_results()


    except Exception as error:
        st.error("Unable to calculate dynamic pass-through.")
        st.exception(error)
        st.stop()

    # ------------------------------------------------------------
    #Filter selected combination
    # ------------------------------------------------------------

    selected_dynamic = dynamic_data[
        (dynamic_data["country"] == dynamic_country) &
        (dynamic_data["product"] == dynamic_product)
    ].copy()

    selected_dynamic = selected_dynamic.sort_values("month")

    if selected_dynamic.empty:
        st.warning("No dynamic model results available.")

    else:

        # --------------------------------------------------------
        #Create line chart
        # --------------------------------------------------------

        fig_dynamic = px.line(
            selected_dynamic,
            x="month",
            y="cumulative_pass_through_pct",
            markers=True,
            title=(
                f"Dynamic Pass-Through: "
                f"{dynamic_countries[dynamic_country]} - "
                f"{dynamic_products[dynamic_product]}"
            ),
            labels={
                "month": "Months After ECB Rate Change",
                "cumulative_pass_through_pct":
                    "Cumulative Pass-Through (%)"
            }
        )

        fig_dynamic.update_traces(
            line_color="#2563EB",
            line_width=3,
            marker_size=8
        )


            # --------------------------------------------------------
        # Improve dynamic chart readability
        # --------------------------------------------------------

        # Determine minimum and maximum cumulative responses
        y_min = selected_dynamic[
            "cumulative_pass_through_pct"
        ].min()

        y_max = selected_dynamic[
            "cumulative_pass_through_pct"
        ].max()

        # Include zero in the visible range
        y_min = min(y_min, 0)
        y_max = max(y_max, 0)

        # Add padding around the data
        y_range = y_max - y_min

        # Handle constant values
        padding = max(y_range * 0.15, 1.0)

        # Configure chart layout
        fig_dynamic.update_layout(
            template="plotly_white",
            height=500,
            hovermode="x unified",

            xaxis=dict(
                title="Months After ECB Rate Change",
                dtick=1
            ),

            yaxis=dict(
                title="Cumulative Pass-Through (%)",
                range=[
                    y_min - padding,
                    y_max + padding
                ],
                zeroline=True,
                zerolinecolor="gray",
                zerolinewidth=1
            ),

            margin=dict(
                l=60,
                r=30,
                t=80,
                b=60
            )
        )

        

        st.plotly_chart(
            fig_dynamic,
            width="stretch"
        )

        # --------------------------------------------------------
        #Display cumulative responses
        # --------------------------------------------------------

        st.subheader("Cumulative Response by Horizon")

        metric_cols = st.columns(3)

        for col, month in zip(metric_cols, [3, 6, 12]):

            value = selected_dynamic.loc[
                selected_dynamic["month"] == month,
                "cumulative_pass_through_pct"
            ]

            with col:
                if not value.empty:
                    st.metric(
                        label=f"After {month} Months",
                        value=f"{value.iloc[0]:.2f}%"
                    )
                else:
                    st.metric(
                        label=f"After {month} Months",
                        value="N/A"
                    )

        # --------------------------------------------------------
        #Methodological explanation
        # --------------------------------------------------------
        st.caption(
            "Model-implied cumulative response to a hypothetical "
            "one-percentage-point ECB rate change. "
        )

        # ----------------------------------------------------
        # Display model information and diagnostics
        # ----------------------------------------------------

        with st.expander("Model Information & Diagnostics"):


            # Select the current country-product combination
            selected_model = model_info[
                (model_info["country"] == dynamic_country) &
                (model_info["product"] == dynamic_product)
            ]

            if selected_model.empty:

                st.warning("No model information available.")

            else:

                model_row = selected_model.iloc[0]

                # Display model metrics
                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric(
                        "Selected ECB Lags",
                        int(model_row["max_lag"])
                    )

                with col2:
                    st.metric(
                        "Adjusted R²",
                        f"{model_row['adjusted_r2']:.3f}"
                    )

                with col3:
                    st.metric(
                        "BIC",
                        f"{model_row['bic']:.2f}"
                    )

                # Display residual diagnostics
                st.subheader("Residual Diagnostics")

                st.write(
                    "Durbin-Watson:",
                    round(model_row["durbin_watson"], 3)
                )

                st.write(
                    "Ljung-Box p-value (Lag 6):",
                    round(model_row["ljung_box_p6"], 4)
                )

                st.write(
                    "Ljung-Box p-value (Lag 12):",
                    round(model_row["ljung_box_p12"], 4)
                )

                # Display diagnostic interpretation
                if model_row["no_significant_autocorrelation"]:

                    st.success(
                        "No statistically significant residual "
                        "autocorrelation detected at the tested lags."
                    )

                else:

                    st.warning(
                        "Residual autocorrelation detected. "
                        "Interpret this model with additional caution."
                    )


# ------------------------------------------------------------
#Display data source
# ------------------------------------------------------------

st.divider()

st.caption(
    "Data source: European Central Bank (ECB) Data Portal"
)
