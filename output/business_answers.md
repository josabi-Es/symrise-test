# Business Answers

All numbers come from the `gold` schema. Text values are in uppercase, as in silver and gold. The queries are in [`sql/queries.sql`](../sql/queries.sql) and [`notebook/kpis.ipynb`](../notebook/kpis.ipynb). The images are made by [`notebook/kpis.ipynb`](../notebook/kpis.ipynb). Under each chart you see what is left out.

## Question 1. What are the top 5 product categories by revenue?

**Columns used:** `category` and `subcategory` (products), `total_amount_usd` (sales).

![Question 1](images/q1_revenue_by_category.png)

There are only 2 categories, so a top 5 is not possible.

How it is calculated:

- Revenue = sum of `total_amount_usd`.
- Sales = number of sales.

| Category | Revenue (USD) | Sales |
|---|---|---|
| FLAVOR | 282,990 | 46 |
| FRAGRANCE | 191,096 | 42 |
| UNKNOWN (product `P999`) | 5,400 | 1 |

Top 5 subcategories, as extra detail:

| Subcategory | Revenue (USD) |
|---|---|
| FRUITY | 98,980 |
| SWEET | 85,930 |
| FLORAL | 64,843 |
| ORIENTAL | 53,193 |
| FRESH | 43,275 |

**Answer:** Flavor sells the most, with 282,990 USD.

## Question 2. Which region has the highest average customer satisfaction?

**Columns used:** `region_developed` (products), `overall_satisfaction` (feedback).

![Question 2](images/q2_satisfaction_by_region.png)

Only ratings from 1 to 5 are used.

How it is calculated:

- Average satisfaction = sum of `overall_satisfaction` / number of ratings.
- Feedback = number of ratings.

| Region | Average satisfaction | Feedback |
|---|---|---|
| NORTH AMERICA | 4.65 | 12 |
| EMEA | 4.41 | 19 |
| LATAM | 4.13 | 8 |
| APAC | 4.07 | 14 |
| UNKNOWN (product `P999`) | 3.20 | 1 |

**Answer:** North America, with 4.65 out of 5.

## Question 3. What is the relationship between number of ingredients and satisfaction?

**Columns used:** `num_ingredients` (products), `overall_satisfaction` (feedback).

![Question 3](images/q3_ingredients_vs_satisfaction.png)

How it is calculated:

- Ingredients = a group made from `num_ingredients`.
- Average satisfaction and Feedback = same as question 2, per group.
- Correlation = from -1 to 1. Near 0 means almost no link.

| Ingredients | Average satisfaction | Feedback |
|---|---|---|
| 01 TO 08 | 4.45 | 19 |
| 09 TO 13 | 4.36 | 18 |
| 14 OR MORE | 4.16 | 15 |

Correlation: **-0.29** (52 feedback). Products `P024` (no value) and `P033` (`-5`) are not used.

**Answer:** products with more ingredients have a little lower satisfaction. The link is weak, so complexity is not the main reason for satisfaction.

## Question 4. Which products have falling sales? (last 2 quarters)

**Columns used:** `product_id`, `transaction_date` and `total_amount_usd` (sales).

![Question 4](images/q4_sales_trend.png)

| Quarter | Sales | Products | Revenue (USD) | Last sale | Per day (USD) |
|---|---|---|---|---|---|
| 2024 Q1 | 34 | 20 | 178,446 | 30 March | 1,961 |
| 2024 Q2 | 35 | 34 | 189,823 | 30 June | 2,086 |
| 2024 Q3 | 20 | 14 | 111,218 | **20 August** | 2,181 |

The last quarter is not complete: the data ends on 20 August 2024. So we compare **revenue per day**, not total revenue.

How it is calculated:

- Quarter = taken from the sale date.
- Sales = number of sales. Products = number of different products.
- Revenue = sum of `total_amount_usd`. Last sale = newest sale date.
- Per day = revenue / days with data: 91 in Q1 and Q2, 51 in Q3.
- Falling = less revenue per day in Q3 than in Q2.

| Result | Products |
|---|---|
| Sell in both quarters, and more per day in Q3 | 7 (`P001` to `P005`, `P012`, `P013`) |
| Sold in Q2, no sale in Q3 yet | 27 |
| Falling | 0 |

**Answer:** no product shows a clear fall. Most products sell about once per quarter, so one missing sale is not a trend. We need the complete Q3 to answer this question well.

## Question 5. What is the profit margin for each category?

**Columns used:** `category` and `primary_ingredient` (products), `quantity_kg` and `total_amount_usd` (sales), `cost_per_kg_usd` (ingredient costs).

![Question 5](images/q5_margin_by_category.png)

How it is calculated:

- Revenue = sum of `total_amount_usd`, only for sales with a known cost.
- Cost = sum of (kg sold x cost per kg of the primary ingredient).
- Margin = (revenue - cost) / revenue. FLAVOR: (282,990 - 92,581) / 282,990 = 67.3 %.

| Category | Revenue (USD) | Cost (USD) | Margin |
|---|---|---|---|
| FLAVOR | 282,990 | 92,581 | 67.3 % |
| FRAGRANCE | 191,096 | 95,843 | 49.8 % |

**Answer:** Flavor has the best margin, 67.3 %. Fragrance sells less and its ingredients cost more.

The margin is an estimate: only the cost of the primary ingredient is known, not the full recipe. Sale `T059` (product `P999`) has no cost, so it is not used here. Sale `T024` has a cost but no total amount: without it, FLAVOR would be 68.1 %.
