# Data Quality Report

Issues found in the 4 CSV files. The line is the line in the CSV file (line 1 is the header).

Every warning is also saved in `infra.error_log` when the pipeline runs. The `warnings` column of `infra.view_last_run` counts them per table in the last run:

![Last run in pgAdmin](images/db_last_run.png)

## Fixed by the pipeline

| # | File, line | Issue | What the pipeline does |
|---|---|---|---|
| 1 | products, 3 and 12 | `P002` appears twice, same data | Keeps one row |
| 2 | ingredient_costs, 2 and 19 | `Lemon Oil` has two ids (`I001`, `I018`), same cost | Uses `I001`, the lowest id |
| 3 | products, 26 | `num_ingredients` of `P024` is the text `NULL` | Real null in silver, group `UNKNOWN` in gold |
| 4 | sales, 77 | Date `7/15/2024` (`T076`) | Read as 15 July 2024 |
| 5 | products, 31 | `product_name` of `P029` is empty | Shown as `UNKNOWN: NO NAME IN SOURCE` in gold |
| 6 | products, 13; feedback, 37 and 40 | Same value, different case: `active`, `yes`, `YES` | All text in uppercase: `ACTIVE`, `YES`. Logged as `spellings merged` |
| 7 | all files | Accents, odd characters, double spaces (none found today) | Removed, so `Café` and `cafe` are the same value |

## Open: ask the client

| # | File, line | Issue | What the pipeline does now | Question for the client | Effect on answers |
|---|---|---|---|---|---|
| 8 | sales, 12 and 57 | `T011` twice with different date and amount | Keeps the first row (February) | Which row is right, or are they two sales? | Question 1 changes by 85 USD |
| 9 | sales, 60; feedback, 35 | Product `P999` does not exist | Added to `dim_product` as `UNKNOWN` | Which product is it? | 5,400 USD shown as `UNKNOWN` category |
| 10 | products, 42 | Date `15-12-2023` (`P040`) | Set to null | Is it day first? | None |
| 11 | sales, 78 | Date `07-18-2024` (`T077`) | Set to null, quarter `UNKNOWN` | Is it 18 July 2024? | Question 4 misses 3,300 USD |
| 12 | sales, 25 | `total_amount_usd` of `T024` is empty | Kept as null | Is it 44 kg x 175 USD = 7,700 USD? | Questions 1, 4 and 5 miss 7,700 USD |
| 13 | products, 35 | `num_ingredients` of `P033` is `-5` | Kept, not used in question 3 | What is the real value? | Question 3 |
| 14 | feedback, 53 | `F052` has `quality_rating` 6.0 and `overall_satisfaction` 5.2 | Kept, not used in questions 2 and 3 | Typo for 5.0, or another scale? | Questions 2 and 3 |
| 15 | products, 21 | `launch_date` of `P019` is empty | Null | What is the launch date? | None |
| 16 | sales, 84; feedback, 54 | `customer_id` empty (`T083`, `F053`) | Null | Who is the customer? | None |
| 17 | feedback, 25 | `quality_rating` of `F024` is empty | Null | What is the rating? | None |
| 18 | feedback, 32 | `would_reorder` is `MAYBE` (`F031`) | Kept | Yes, no or null? | None |

## Checked, not an issue

- All ids follow the pattern: one letter and 3 digits (`P001`, `T001`, `F001`, `I001`).
- Every sale has `quantity_kg x unit_price_usd = total_amount_usd`, except `T024` (empty total).
- Each product is sold in only one region, and it is always the region where it was developed.
- 27 customers buy in more than one region. This is fine: they buy different products.

## Rows per layer

| Table | Bronze | Silver | Why it changes |
|---|---|---|---|
| products | 41 | 40 | `P002` repeated |
| sales_transactions | 90 | 89 | `T011` repeated |
| customer_feedback | 55 | 55 | |
| ingredient_costs | 42 | 42 | |
| dim_product (gold) | | 41 | 40 products plus `P999` as `UNKNOWN` |

The same numbers in PostgreSQL:

![Layers in pgAdmin](images/db_layers.png)
