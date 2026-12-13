# ECB Interest Rate Pass-Through Dashboard

## 1. Project Overview

This project investigates two questions:

1. **How much** of an ECB interest rate change is passed on to bank customers?
2. **How quickly** do bank interest rates adjust?

The analysis covers Germany, France, Italy, Spain, the Netherlands and the euro area.

Three banking products are analyzed:
- Mortgage Loans
- Overnight Deposits
- Term Deposits

The project combines ECB data, SQLite, Python, statistical models and an interactive Streamlit dashboard.

## 2. Dashboard Features

The dashboard provides three views:

**Interest Rate Trends**
- Compare ECB and bank interest rates over time.
- Filter by country and banking product.

**Country Comparison**
- Compare historical interest rate pass-through across countries.
- Explore ECB tightening and easing periods.

**Dynamic Pass-Through**
- Analyze estimated interest rate adjustments over 12 months.
- Compare responses after 3, 6 and 12 months.
- View model performance and residual diagnostics.

## 3. Installation with Docker

### Start the Application

Clone the repository and open the project directory.

Run:

`docker compose up --build -d`

Open the dashboard in your browser:

**http://localhost:8501**

### Automatic Data Initialization

On startup, the application checks whether the SQLite database exists.

If required, it automatically:
1. Creates the database.
2. Downloads interest rate data from the ECB Data Portal.
3. Stores the data in SQLite.
4. Starts the Streamlit dashboard.

The database is stored in `data/ecb_rates.db` and is not included in Git.

### Stop the Application

`docker compose down`

## 4. Data and Methodology

**Data Source:** European Central Bank (ECB) Data Portal.

### Historical Pass-Through

Measures the change in bank interest rates relative to the ECB rate change.

**Pass-Through (%) = (Bank Rate Change / ECB Rate Change) × 100**

The analysis compares two periods:
- Tightening: June 2022 to September 2023
- Easing: September 2023 to June 2025

### Dynamic Pass-Through

Autoregressive distributed-lag models estimate how bank interest rates adjust over time.

- Monthly ECB interest rate changes are used.
- Models with 3, 6, 9 and 12 ECB lags are compared.
- The preferred model is selected using BIC, because of model complexity
- Residual autocorrelation is checked using Ljung-Box tests.

The models provide statistical estimates, not proven causal effects.

## 5. Key Findings

### Historical Pass-Through

During the ECB tightening period, Germany showed:

| Banking Product | Pass-Through |
|---|---:|
| Mortgage Loans | 34.44% |
| Overnight Deposits | 12.67% |
| Term Deposits | 67.78% |

Term deposits showed stronger pass-through than overnight deposits.

### Dynamic Pass-Through

For German mortgage loans, the selected model estimated:

| Months After ECB Rate Change | Cumulative Response |
|---|---:|
| 0 | 1.18% |
| 3 | 14.01% |
| 6 | 15.24% |
| 12 | 15.51% |

The results suggest that the estimated adjustment occurs mainly during the first few months.

## 6. Limitations and Future Improvements

- The dynamic models use a relatively small monthly dataset.
- Other economic factors not included.
- Some models show remaining residual autocorrelation.
- Future work could investigate alternative time-series models, such as ARMAX or DCC-GARCH.
- Differences between tightening and easing responses could be analyzed more explicitly.

## 7. Project Structure

| File | Description |
|---|---|
| `app/main.py` | Streamlit dashboard |
| `src/ecb_api.py` | ECB API connection |
| `src/data_loader.py` | Data ingestion |
| `src/database.py` | SQLite database management |
| `src/initialize_database.py` | Automatic database initialization |
| `src/analysis.py` | Statistical analysis and models |
| `notebooks/pass_through_analysis.ipynb` | Exploratory analysis |
| `Dockerfile` | Docker image configuration |
| `docker-compose.yml` | Container configuration |
| `requirements.txt` | Python dependencies |


## 8. AI Assistance
This project was developed with the assistance of AI tools, including Microsoft Copilot and DeepSeek.
These tools were used to support coding, debugging, documentation, and the exploration of technical solutions.
