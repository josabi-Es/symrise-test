/* Business questions on gold */

/* Q1. Top revenue categories */

/* By category */
SELECT p.category,
       SUM(s.total_amount_usd) AS revenue_usd,
       COUNT(*) AS sales
FROM gold.fact_sales s
JOIN gold.dim_product p USING (product_id)
GROUP BY p.category
ORDER BY revenue_usd DESC;

/* Top 5 subcategories */
SELECT p.subcategory,
       SUM(s.total_amount_usd) AS revenue_usd
FROM gold.fact_sales s
JOIN gold.dim_product p USING (product_id)
GROUP BY p.subcategory
ORDER BY revenue_usd DESC
LIMIT 5;

/* Q2. Best satisfaction region */

/* By developed region */
SELECT p.region_developed AS region,
       AVG(f.overall_satisfaction) AS avg_satisfaction,
       COUNT(*) AS feedbacks
FROM gold.fact_feedback f
JOIN gold.dim_product p USING (product_id)
WHERE f.overall_satisfaction BETWEEN 1 AND 5
GROUP BY region
ORDER BY avg_satisfaction DESC;

/* Q3. Ingredients and satisfaction */

/* By ingredient band */
SELECT p.ingredient_band,
       AVG(f.overall_satisfaction) AS avg_satisfaction,
       COUNT(*) AS feedbacks
FROM gold.fact_feedback f
JOIN gold.dim_product p USING (product_id)
WHERE f.overall_satisfaction BETWEEN 1 AND 5
GROUP BY p.ingredient_band
ORDER BY p.ingredient_band;

/* Correlation number */
SELECT CORR(p.num_ingredients, f.overall_satisfaction) AS correlation,
       COUNT(*) AS feedbacks
FROM gold.fact_feedback f
JOIN gold.dim_product p USING (product_id)
WHERE p.num_ingredients > 0
  AND f.overall_satisfaction BETWEEN 1 AND 5;

/* Q4. Products losing sales */

/* Totals per quarter */
SELECT year_quarter,
       COUNT(*) AS sales,
       COUNT(DISTINCT product_id) AS products,
       SUM(total_amount_usd) AS revenue_usd,
       MIN(sale_date) AS first_sale,
       MAX(sale_date) AS last_sale
FROM gold.fact_sales
GROUP BY year_quarter
ORDER BY year_quarter;

/* Trend per day */
WITH bounds AS (
    SELECT CAST(date_trunc('quarter', MAX(sale_date)) AS date) AS cur_start,
           CAST(date_trunc('quarter', MAX(sale_date)) - interval '3 months' AS date) AS prev_start,
           MAX(sale_date) AS last_day
    FROM gold.fact_sales
),
days AS (
    SELECT cur_start,
           prev_start,
           cur_start - prev_start AS prev_days,
           last_day - cur_start + 1 AS cur_days
    FROM bounds
),
per_product AS (
    SELECT s.product_id,
           p.product_name,
           COALESCE(SUM(s.total_amount_usd) FILTER (
               WHERE s.sale_date >= d.prev_start AND s.sale_date < d.cur_start), 0) AS prev_revenue,
           COALESCE(SUM(s.total_amount_usd) FILTER (
               WHERE s.sale_date >= d.cur_start), 0) AS cur_revenue
    FROM gold.fact_sales s
    JOIN gold.dim_product p USING (product_id)
    CROSS JOIN days d
    GROUP BY s.product_id, p.product_name
)
SELECT product_id,
       product_name,
       prev_revenue / d.prev_days AS prev_q_per_day,
       cur_revenue / d.cur_days AS cur_q_per_day,
       CASE
           WHEN prev_revenue = 0 THEN 'no sales in previous quarter'
           WHEN cur_revenue = 0 THEN 'no sales in current quarter yet'
           WHEN cur_revenue / d.cur_days < prev_revenue / d.prev_days THEN 'falling'
           ELSE 'growing'
       END AS trend
FROM per_product
CROSS JOIN days d
ORDER BY trend, product_id;

/* Q5. Margin by category */

/* Estimated margin */
SELECT p.category,
       SUM(s.total_amount_usd) AS revenue_usd,
       SUM(s.estimated_cost_usd) AS cost_usd,
       100 * (SUM(s.total_amount_usd) - SUM(s.estimated_cost_usd))
             / SUM(s.total_amount_usd) AS margin_pct
FROM gold.fact_sales s
JOIN gold.dim_product p USING (product_id)
WHERE s.estimated_cost_usd IS NOT NULL
GROUP BY p.category
ORDER BY margin_pct DESC;

/* Useful checks */

/* Products with unknowns */
SELECT product_id, product_name, category, num_ingredients, ingredient_band
FROM gold.dim_product
WHERE product_name LIKE 'UNKNOWN%'
   OR category = 'UNKNOWN'
   OR ingredient_band = 'UNKNOWN';

/* Rows per table */
SELECT 'dim_product' AS table_name, COUNT(*) AS rows FROM gold.dim_product
UNION ALL
SELECT 'fact_sales', COUNT(*) FROM gold.fact_sales
UNION ALL
SELECT 'fact_feedback', COUNT(*) FROM gold.fact_feedback;

/* Last pipeline runs */
SELECT layer, table_name, status, row_count, message
FROM infra.run_log
ORDER BY started_at DESC
LIMIT 20;

/* Values to review */
SELECT layer, table_name, message
FROM infra.error_log
WHERE level = 'warning'
ORDER BY failed_at DESC
LIMIT 20;
