Hotel Booking Cancellations, Room Rates and Customer Spending: An Exploratory Analysis
Course: CISC7204 - Data Science and Data Visualization
Institution: University of Macau (Academic year 2026-2027, Semester 1)
Class & Team: Class K - Team 03 (Pair 12 + Pair 6 + Pair 10)

📌 Project Overview
This repository contains the complete final project archive for CISC7204 Class K, Team 03. The project conducts an exploratory data analysis on a dataset of 119,390 hotel bookings and 83,590 customer profiles from two Portuguese hotels.

We investigate four main research questions (RQs):

RQ1: How does cancellation proportion vary by booking lead time and hotel?

RQ2: How do month and stay length relate to Average Daily Rate (ADR), including comparisons within the same conditions?

RQ3: How do once-stayed and repeat-stayed profiles differ in spending per completed booking and spending composition?

RQ4: Do common channels show similar lead-time rankings in booking records and customer histories?

📂 Data Sources
The project utilizes two primary datasets (original files are retained in the data/ folder):

Main Booking Data (hotel_bookings.csv): 119,390 rows, 32 columns. Source: Antonio et al. (2019), Kaggle Hotel Booking Demand.

Supplementary Customer Data (HotelCustomersDataset.xlsx): 83,590 profiles, 31 original columns. Source: Antonio et al. (2020), Kaggle A hotel's customers dataset.

Note: The analysis excludes identifier columns and publishes aggregate results to ensure data privacy.

✨ Key Deliverables & Features
Jupyter Notebook (*.ipynb): Contains the complete data preparation, eligibility filtering, metric calculations, and visualization generation.

Local Dash Application: A five-tab interactive dashboard built with Dash/Plotly for visualizing the metrics.

Automated Tests: A suite of 140 tests to ensure numerical consistency and data pipeline integrity.

Visualizations (Figures 1-8): Static charts generated with Matplotlib and Seaborn, accompanied by detailed markdown explanations evaluating their truthfulness, functionality, aesthetics, and insights (following Alberto Cairo's guidelines).

Aggregated CSVs: Cleaned and grouped data tables stored in the tables/ directory for reproducibility.

🛠️ Installation & Reproduction Manual
Follow these steps to test-run the project locally:

1. Environment Setup
Clone this repository to your local machine:

git clone https://github.com/MOYEHUA/cisc7204-final-project.git
cd cisc7204-final-project
2. Install Dependencies
Install the required Python packages. (Ensure you have Python 3.8+ installed):
(If requirements.txt is missing, run: pip install pandas numpy matplotlib seaborn dash plotly openpyxl jupyter)

3. Running the Jupyter Notebook
Launch Jupyter Notebook to view the data analysis and figures:
jupyter notebook
Open the main .ipynb file and run the cells sequentially. The notebook will generate the figures and output CSVs.

4. Running the Dash Application (Optional)
To launch the interactive 5-tab dashboard locally:
python app.py
Open your web browser and navigate to http://127.0.0.1:8050/.

👥 Individual Contributions
XIE Mingzhou: Development and integration.

MO Yehua: Analytical definitions and interpretation.

LYU Cheng: Quality review and consistency.

CHEN Xiaotong: Narrative integration and presentation.

ZOU Zixi: Decision and document records.

LI Yuqiao: Progress tracking and communication requirements.

📄 License & Attribution
The datasets are used under CC BY 4.0. Please refer to the original publications (Antonio et al., 2019; Antonio et al., 2020) for dataset attribution.
