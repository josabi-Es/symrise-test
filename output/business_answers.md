# Business Answers

All numbers come from the `gold` schema. Text values are in uppercase, as in silver and gold. The queries are in `sql/queries.sql` and `notebook/kpis.ipynb`. The images are the Power BI report (`powerbi/`).

## Question 1. What are the top 5 product categories by revenue?

![Question 1](images/q1_revenue_by_category.png)

There are only 2 categories, so a top 5 is not possible.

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

![Question 2](images/q2_satisfaction_by_region.png)

Only ratings from 1 to 5 are used.

| Region | Average satisfaction | Feedback |
|---|---|---|
| NORTH AMERICA | 4.65 | 12 |
| EMEA | 4.41 | 19 |
| LATAM | 4.13 | 8 |
| APAC | 4.07 | 14 |
| UNKNOWN (product `P999`) | 3.20 | 1 |

**Answer:** North America, with 4.65 out of 5.

## Question 3. What is the relationship between number of ingredients and satisfaction?

![Question 3](images/q3_ingredients_vs_satisfaction.png)

| Ingredients | Average satisfaction | Feedback |
|---|---|---|
| 01 TO 08 | 4.45 | 19 |
| 09 TO 13 | 4.36 | 18 |
| 14 OR MORE | 4.16 | 15 |

Correlation: **-0.29** (52 feedback). Products `P024` (no value) and `P033` (`-5`) are not used.

**Answer:** products with more ingredients have a little lower satisfaction. The link is weak, so complexity is not the main reason for satisfaction.

## Question 4. Which products have falling sales? (last 2 quarters)

![Question 4](images/q4_sales_trend.png)

| Quarter | Sales | Products | Revenue (USD) | Last sale |
|---|---|---|---|---|
| 2024 Q1 | 34 | 20 | 178,446 | 30 March |
| 2024 Q2 | 35 | 34 | 189,823 | 30 June |
| 2024 Q3 | 19 | 13 | 107,918 | **20 August** |

The last quarter is not complete: the data ends on 20 August 2024. So we compare **revenue per day**, not total revenue.

| Result | Products |
|---|---|
| Sell in both quarters, and more per day in Q3 | 7 (`P001` to `P005`, `P012`, `P013`) |
| Sold in Q2, no sale in Q3 yet | 27 |
| Falling | 0 |

**Answer:** no product shows a clear fall. Most products sell about once per quarter, so one missing sale is not a trend. We need the complete Q3 to answer this question well.

## Question 5. What is the profit margin for each category?

![Question 5](images/q5_margin_by_category.png)

Margin = (revenue minus ingredient cost) / revenue. Cost = kg sold x cost per kg of the primary ingredient.

| Category | Revenue (USD) | Cost (USD) | Margin |
|---|---|---|---|
| FLAVOR | 282,990 | 92,581 | 67.3 % |
| FRAGRANCE | 191,096 | 95,843 | 49.8 % |

**Answer:** Flavor has the best margin, 67.3 %. Fragrance sells less and its ingredients cost more.

The real margin is lower: only the cost of the primary ingredient is known, not the full recipe. Sale `P999` has no cost, so it is not used here.
