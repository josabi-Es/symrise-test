/* Business questions on gold. Each query becomes a view: title Q1. Revenue by category gives gold.view_q1_revenue_by_category. */

/* Q1. Revenue by category */
SELECT p.category,
       ROUND(SUM(s.total_amount_usd)::numeric, 0)::float AS revenue_usd,
       COUNT(*) AS sales
FROM gold.fact_sales s
JOIN gold.dim_product p USING (product_id)
GROUP BY p.category
ORDER BY revenue_usd DESC;

/* Q1. Top 5 subcategories */
SELECT p.subcategory,
       ROUND(SUM(s.total_amount_usd)::numeric, 0)::float AS revenue_usd
FROM gold.fact_sales s
JOIN gold.dim_product p USING (product_id)
GROUP BY p.subcategory
ORDER BY revenue_usd DESC
LIMIT 5;

/* Q2. Satisfaction by region */
SELECT p.region_developed AS region,
       ROUND(AVG(f.overall_satisfaction)::numeric, 2)::float AS avg_satisfaction,
       COUNT(*) AS feedbacks
FROM gold.fact_feedback f
JOIN gold.dim_product p USING (product_id)
WHERE f.overall_satisfaction BETWEEN 1 AND 5
GROUP BY region
ORDER BY avg_satisfaction DESC;

/* Q3. Satisfaction by ingredient band */
SELECT p.ingredient_band,
       ROUND(AVG(f.overall_satisfaction)::numeric, 2)::float AS avg_satisfaction,
       COUNT(*) AS feedbacks
FROM gold.fact_feedback f
JOIN gold.dim_product p USING (product_id)
WHERE f.overall_satisfaction BETWEEN 1 AND 5
GROUP BY p.ingredient_band
ORDER BY p.ingredient_band;

/* Q3. Ingredients vs satisfaction */
SELECT ROUND(CORR(p.num_ingredients, f.overall_satisfaction)::numeric, 2)::float AS correlation,
       COUNT(*) AS feedbacks
FROM gold.fact_feedback f
JOIN gold.dim_product p USING (product_id)
WHERE p.num_ingredients > 0
  AND f.overall_satisfaction BETWEEN 1 AND 5;

/* Q4. Sales by quarter */
SELECT year_quarter,
       COUNT(*) AS sales,
       COUNT(DISTINCT product_id) AS products,
       ROUND(SUM(total_amount_usd)::numeric, 0)::float AS revenue_usd,
       MIN(sale_date) AS first_sale,
       MAX(sale_date) AS last_sale
FROM gold.fact_sales
GROUP BY year_quarter
ORDER BY year_quarter;

/* Q4. Last quarter vs previous, per day */
WITH bounds AS (
    SELECT date_trunc('quarter', MAX(sale_date))::date AS cur_start,
           (date_trunc('quarter', MAX(sale_date)) - interval '3 months')::date AS prev_start,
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
       ROUND((prev_revenue / d.prev_days)::numeric, 1)::float AS prev_q_per_day,
       ROUND((cur_revenue / d.cur_days)::numeric, 1)::float AS cur_q_per_day,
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
SELECT p.category,
       ROUND(SUM(s.total_amount_usd)::numeric, 0)::float AS revenue_usd,
       ROUND(SUM(s.estimated_cost_usd)::numeric, 0)::float AS cost_usd,
       ROUND((100 * (SUM(s.total_amount_usd) - SUM(s.estimated_cost_usd))
             / SUM(s.total_amount_usd))::numeric, 1)::float AS margin_pct
FROM gold.fact_sales s
JOIN gold.dim_product p USING (product_id)
WHERE s.estimated_cost_usd IS NOT NULL
GROUP BY p.category
ORDER BY margin_pct DESC;

/* Products with unknown values */
SELECT product_id, product_name, category, num_ingredients, ingredient_band
FROM gold.dim_product
WHERE product_name LIKE 'UNKNOWN%'
   OR category = 'UNKNOWN'
   OR ingredient_band = 'UNKNOWN';
