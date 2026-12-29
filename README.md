
# AI-Powered E-Commerce Business Anomaly Monitoring System

An end-to-end data analytics and AI automation project that detects unusual e-commerce business activity, stores anomaly results in PostgreSQL, generates AI-assisted explanations using Google Gemini, sends email alerts, and presents insights through Power BI dashboards.

## 1. Project Overview

E-commerce businesses generate large volumes of transactional data. Unusual changes in sales, order volume, cancellations, or other business metrics can indicate operational problems that require investigation.

This project implements an automated anomaly monitoring workflow using Python, PostgreSQL, statistical techniques, a generative AI model, email notifications, and Power BI.

The system analyzes historical retail transactions, identifies unusual business patterns, stores detected anomalies, generates explanations, and notifies configured recipients about eligible high-priority anomalies.

**Important:** This is an automated analytical pipeline tested on historical data. It is not a live production monitoring system.

## 2. Business Problem

Business teams need to identify unusual changes in important metrics without manually examining thousands of transaction records.

The project addresses the following requirements:

- Detect unusual changes in sales and order activity.
- Identify unusual cancellation patterns.
- Store anomaly records for investigation.
- Generate understandable explanations for detected anomalies.
- Recommend business checks based on available evidence.
- Notify configured recipients about eligible anomalies.
- Present business performance and anomaly insights in dashboards.

## 3. Project Objectives

1. Build a structured data pipeline.
2. Perform data preparation and analytical transformations using PostgreSQL.
3. Implement statistical anomaly detection using Python.
4. Persist anomaly results in PostgreSQL.
5. Generate structured AI explanations using Gemini.
6. Automate email notifications with duplicate prevention.
7. Develop interactive Power BI dashboards.
8. Schedule the entire pipeline using Windows Task Scheduler.

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Pipeline orchestration and anomaly detection |
| PostgreSQL | Data storage and analytical queries |
| pgAdmin | Database management |
| Pandas | Data processing |
| NumPy | Numerical calculations |
| Google Gemini API | AI-generated anomaly explanations |
| SMTP / Gmail | Email notifications |
| Power BI | Interactive dashboards |
| VS Code | Development environment |
| Windows Task Scheduler | Automated execution |
| Git / GitHub | Version control and project publication |

## 5. Dataset

**Dataset:** UCI Online Retail II

**Source:** https://archive.ics.uci.edu/dataset/502/online+retail+ii

The dataset contains historical online retail transactions.

Important columns include:

- Invoice
- StockCode
- Description
- Quantity
- InvoiceDate
- Price
- Customer ID
- Country

The combined dataset contains 1,067,371 transaction lines.

### Data Quality Observations

The initial data audit identified:

| Data quality issue | Records |
|---|---:|
| Missing customer IDs | 243,007 |
| Missing descriptions | 2,928 |
| Cancelled invoice lines | 19,494 |
| Negative quantity rows | 22,950 |
| Zero price rows | 6,202 |
| Negative price rows | 5 |
| Excess exact duplicate rows | 34,335 |

These are separate audit categories and should not be added together as though they represent mutually exclusive records.

## 6. System Architecture

The project follows this workflow:

1. Historical transaction data is loaded into PostgreSQL.
2. Data is validated and prepared for analysis.
3. SQL views calculate business metrics.
4. Python performs anomaly detection.
5. Detected anomalies are loaded into PostgreSQL.
6. Gemini generates explanations for pending anomalies.
7. Eligible anomalies are sent through email notifications.
8. Power BI presents business and anomaly insights.
9. Windows Task Scheduler executes the Python orchestrator automatically.

### Architecture Diagram

```mermaid
flowchart TD
    A["UCI Online Retail II Dataset"]

    subgraph INITIAL["Initial Data Preparation"]
        B["Python: load_raw_data.py"]
        C[("PostgreSQL: raw schema")]
        D["SQL: Validation and Cleaning"]
        E[("PostgreSQL: staging schema")]
        F["SQL: KPI and Analytics Views"]
        G[("PostgreSQL: analytics schema")]

        A --> B --> C --> D --> E --> F --> G
    end

    subgraph AUTOMATION["Scheduled Python Monitoring Pipeline"]
        H["Windows Task Scheduler"]
        I["run_pipeline.py"]
        J["anomaly_detection.py"]
        K["load_anomalies_to_postgres.py"]
        L[("monitoring.anomaly_results")]
        M["llm_anomaly_explainer.py"]
        N["Google Gemini API"]
        O[("monitoring.anomaly_explanations")]
        P["email_alerts.py"]
        Q["Gmail SMTP"]

        H --> I --> J
        G --> J
        J --> K --> L --> M
        M <--> N
        M --> O --> P --> Q
    end

    subgraph REPORTING["Business Intelligence"]
        R["Power BI"]
        S["Executive Overview"]
        T["Anomaly Monitoring"]
        U["AI Anomaly Investigation"]

        G --> R
        L --> R
        O --> R
        R --> S
        R --> T
        R --> U
    end
```

The architecture separates initial historical data preparation from the recurring monitoring pipeline. The scheduled pipeline analyzes the existing analytical data; it does not need to reimport the original dataset on every run.

## 7. Anomaly Detection Methodology

The system analyzes business metrics including:

- Gross sales
- Net revenue proxy
- Cancellation value
- Total orders
- Units sold
- Cancellation rate

The detection process uses statistical approaches.

### Rolling Z-Score

Compares an observation with a historical rolling mean and standard deviation.

### Robust Z-Score

Uses a rolling median and median absolute deviation (MAD), reducing sensitivity to extreme historical observations.

### Baseline Configuration

- Historical observation window: 14 recorded observations.
- Minimum baseline observations: 7.
- Standard Z-score threshold: absolute value greater than or equal to 3.
- Robust Z-score threshold: absolute value greater than or equal to 3.5.
- Severity classification:
  - Critical: anomaly score greater than or equal to 5.
  - High: anomaly score greater than or equal to 4.
  - Medium: remaining detected anomalies.

The baseline uses previous observations rather than including the current observation in its own reference calculation.

A validated detector execution produced 326 anomaly records:

| Severity | Detected anomalies |
|---|---:|
| Critical | 197 |
| High | 69 |
| Medium | 60 |
| **Total** | **326** |

These counts describe the output of the current detector configuration on this historical dataset. They are not independently verified business incidents.

An anomaly is a statistical signal requiring investigation. It is not proof of fraud, a system failure, or a specific business cause.

## 8. AI-Powered Anomaly Explanation

The project uses the Google Gemini API to generate structured explanations for detected anomalies.

The explanation workflow processes anomalies that do not already have an associated explanation.

The generated information includes:

- Explanation summary
- Potential business impact
- Possible causes
- Recommended investigation checks
- Evidence limitations
- Confidence level

AI-generated explanations are investigative assistance, not verified root-cause findings. Business teams should validate suggested causes against operational evidence.

## 9. PostgreSQL Database Design

The project separates data into logical schemas:

| Schema | Responsibility |
|---|---|
| raw | Original imported transaction data |
| staging | Prepared and validated transaction data |
| analytics | Business metrics and analytical views |
| monitoring | Anomaly results, explanations, and email logs |

Important database objects include:

- `raw.retail_transactions`
- `staging.retail_transactions`
- `analytics.vw_transaction_lines`
- `analytics.vw_daily_sales`
- `analytics.vw_monthly_sales`
- `monitoring.anomaly_results`
- `monitoring.anomaly_explanations`
- `monitoring.email_alert_log`

Unique constraints and database relationships help prevent duplicate anomaly and explanation records.

## 10. Email Notification System

The email alert module sends notifications for eligible Critical and High anomalies to configured recipients.

Features include:

- Multiple configured recipients
- SMTP-based email delivery
- PostgreSQL email delivery logging
- Duplicate prevention for an anomaly-recipient combination

Recipient addresses are maintained separately in `src/recipients.py`.

The system logs successful sends. Email delivery and database logging are separate operations, so the design does not guarantee exactly-once delivery if a failure occurs between those operations.

## 11. Power BI Dashboards

The Power BI report contains three interactive dashboard pages.

### Page 1: Executive Overview

Provides a summary of business performance and key metrics.

### Page 2: Anomaly Monitoring

Displays detected anomalies, severity classifications, and metric trends.

### Page 3: AI Anomaly Investigation

Presents AI-generated explanations, potential business impacts, recommended checks, and investigation details.

**Power BI Report File:**

`powerbi/AI_Ecommerce_Anomaly_Dashboard.pbix`

### Power BI Dashboard Screenshots

#### 1. Executive Overview

![Executive Overview](screenshots/executive_overview.png)

#### 2. Anomaly Monitoring

![Anomaly Monitoring](screenshots/anomaly_monitoring.png)

#### 3. AI Anomaly Investigation

![AI Anomaly Investigation](screenshots/ai_anomaly_investigation.png)

## 12. Automated Pipeline Orchestration

The main orchestrator is:

`src/run_pipeline.py`

It executes four scripts sequentially:

1. `anomaly_detection.py`
2. `load_anomalies_to_postgres.py`
3. `llm_anomaly_explainer.py`
4. `email_alerts.py`

The orchestrator includes:

- Sequential execution
- Execution timeouts
- Logging
- Error detection
- Failure handling
- Stopping downstream steps when a preceding step fails

Windows Task Scheduler is configured to execute the orchestrator automatically on a daily schedule.

The separate `etl_pipeline.py` module is also part of the project source structure.

## 13. Project Directory Structure

```text
AI_Ecommerce_Anomaly_Agent/
│
├── data/
│   └── raw/
│
├── logs/
│
├── notebooks/
│
├── output/
│
├── powerbi/
│   └── AI_Ecommerce_Anomaly_Dashboard.pbix
│
├── reports/
│
├── screenshots/
│   ├── executive_overview.png
│   ├── anomaly_monitoring.png
│   └── ai_anomaly_investigation.png
│
├── sql/
│   ├── 01_schemas.sql
│   ├── 02_raw_table.sql
│   ├── 03_raw_data_validation.sql
│   ├── 04_staging_data_cleaning.sql
│   ├── 05_staging_data_quality.sql
│   ├── 06_analytics_kpis.sql
│   ├── 07_anomaly_table.sql
│   ├── 08_explanations_table.sql
│   └── 09_email_alert_log_table.sql
│
├── src/
│   ├── anomaly_detection.py
│   ├── email_alerts.py
│   ├── etl_pipeline.py
│   ├── llm_anomaly_explainer.py
│   ├── load_anomalies_to_postgres.py
│   ├── load_raw_data.py
│   ├── recipients.example.py
│   └── run_pipeline.py
│
├── tests/
│
├── .gitignore
├── requirements.txt
└── README.md
```

This structure describes the intended public repository layout. Additional files may exist in the local development environment.

Private configuration files, virtual environments, Python cache files, credentials, and sensitive generated data must not be published.

## 14. Installation and Setup

### Prerequisites

- Windows 10 or Windows 11
- Python
- PostgreSQL
- pgAdmin
- Power BI Desktop
- Google Gemini API key
- Gmail account configured for SMTP with an App Password

### Step 1: Clone the Repository

```bash
git clone https://github.com/Mehtabkilledar/AI-Ecommerce-Anomaly-Agent.git
cd AI-Ecommerce-Anomaly-Agent
```

### Step 2: Create a Virtual Environment

```powershell
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root.

Use the following variable names and supply your own credentials:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ecommerce_analytics
DB_USER=your_database_username
DB_PASSWORD=your_database_password

GEMINI_API_KEY=your_gemini_api_key

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email
SMTP_PASSWORD=your_gmail_app_password
ALERT_FROM_EMAIL=your_email
```

Configure any additional variables required by the actual project code.

Do not commit `.env` or expose API keys, database passwords, Gmail App Passwords, or private recipient addresses.

### Step 5: Prepare PostgreSQL

Create the database, schemas, tables, constraints, and analytical views using the SQL scripts supplied with the repository.

Import and prepare the dataset according to the project setup instructions. Review SQL dependencies and execute the scripts in the required order.

### Step 6: Configure Email Recipients

Configure intended recipient addresses in `src/recipients.py` using the format expected by the module.

Keep private recipient addresses out of the public repository.

### Step 7: Execute the Pipeline

```powershell
python src/run_pipeline.py
```

Review the generated log files in the `logs/` directory.

### Step 8: Open Power BI

Open:

`powerbi/AI_Ecommerce_Anomaly_Dashboard.pbix`

Configure database connectivity and refresh the report when required.

## 15. Key Business Metrics

The project calculates:

- Gross Sales
- Cancellation Value
- Return Credit Proxy
- Net Revenue Proxy
- Total Orders
- Total Units Sold
- Average Order Value
- Cancellation Rate
- Total Anomalies
- Critical, High, and Medium Anomalies
- AI Explanation Coverage

### Important Metric Limitation

Net Revenue Proxy is an analytical measure, not verified accounting revenue. Negative quantities are treated as return/credit indicators, not proof that a customer refund was actually paid.

## 16. Project Limitations

- The dataset contains historical transactions rather than live business events.
- Customer IDs are missing for a substantial portion of transactions.
- The dataset does not provide web traffic, conversion rates, marketing spend, or verified payment/refund status.
- Statistical thresholds may produce false positives and false negatives.
- The detection baseline does not fully account for weekday, holiday, or seasonal effects.
- The rolling baseline uses recorded observations; missing calendar dates can affect interpretation.
- Gemini explanations may contain incorrect hypotheses and require human verification.
- Email notifications depend on internet connectivity and external email services.
- The system has not been validated as a production fraud detection solution.

## 17. Future Improvements

Potential extensions include:

- Seasonal and weekday-aware anomaly detection
- Model evaluation using labeled anomaly data
- Automated anomaly feedback from business users
- More detailed monitoring and operational metrics
- Role-based access and deployment to a cloud environment
- Production-grade orchestration and alert delivery reliability

These are potential future improvements, not features currently claimed as implemented.

## 18. Project Outcome

This project demonstrates an integrated analytical workflow combining:

- Data engineering
- SQL-based analytics
- Python automation
- Statistical anomaly detection
- Generative AI integration
- Database persistence
- Email notification automation
- Business intelligence reporting
- Scheduled execution

It demonstrates how analytical outputs can be converted into structured investigation workflows and business-facing insights.

---

**Project:** AI-Powered E-Commerce Business Anomaly Monitoring System  
**Primary Dataset:** UCI Online Retail II  
**Database:** PostgreSQL  
**AI Model Provider:** Google Gemini  
**Dashboard:** Power BI  
**Automation:** Python and Windows Task Scheduler  
**Version Control:** Git and GitHub  

**GitHub Repository:**  
https://github.com/Mehtabkilledar/AI-Ecommerce-Anomaly-Agent
