/* Quick check of the gold views. The views are built from queries.sql on every gold run. */

/* Q1. Revenue by category */
SELECT * FROM gold.view_q1_revenue_by_category;

/* Q1. Top 5 subcategories */
SELECT * FROM gold.view_q1_top_5_subcategories;

/* Q2. Satisfaction by region */
SELECT * FROM gold.view_q2_satisfaction_by_region;

/* Q3. Satisfaction by ingredient band */
SELECT * FROM gold.view_q3_satisfaction_by_ingredient_band;

/* Q3. Ingredients vs satisfaction */
SELECT * FROM gold.view_q3_ingredients_vs_satisfaction;

/* Q4. Sales by quarter */
SELECT * FROM gold.view_q4_sales_by_quarter;

/* Q4. Last quarter vs previous, per day */
SELECT * FROM gold.view_q4_last_quarter_vs_previous_per_day;

/* Q5. Margin by category */
SELECT * FROM gold.view_q5_margin_by_category;

/* Products with unknown values */
SELECT * FROM gold.view_products_with_unknown_values;

/* All views in gold */
SELECT table_name AS view_name FROM information_schema.views WHERE table_schema = 'gold' ORDER BY 1;
