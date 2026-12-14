# Data Quality Report

Issues found in the 4 CSV files. The line is the line in the CSV file (line 1 is the header).

Every warning is also saved in `infra.error_log` when the pipeline runs. Each step of a run is saved in `infra.run_log`.

## Fixed by the pipeline

| # | File, line | Issue | What the pipeline does |
|---|---|---|---|
| 1 | products, 3 and 12 | `P002` appears twice, same data | Keeps one row |
| 2 | ingredient_costs, 2 and 19 | `Lemon Oil` has two ids (`I001`, `I018`), same cost | Uses `I001`, the lowest id |
| 3 | products, 26 | `num_ingredients` of `P024` is the text `NULL` | Real null in silver, group `UNKNOWN` in gold |
| 4 | sales, 77 | Date `7/15/2024` (`T076`) | Read as 15 July 2024 |
| 5 | sales, 78 | Date `07-18-2024` (`T077`) | Read as 18 July 2024: there is no month 18 |
| 6 | products, 42 | Date `15-12-2023` (`P040`) | Read as 15 December 2023: there is no month 15 |
| 7 | products, 31 | `product_name` of `P029` is empty | Shown as `UNKNOWN: NO NAME IN SOURCE` in gold |
| 8 | products, 13; feedback, 37 and 40 | Same value, different case: `active`, `yes`, `YES` | All text in uppercase. Logged as `spellings merged` |
| 9 | all files | Accents, odd characters, double spaces (none found today) | Removed, so `Café` and `cafe` are the same value |

A date like `05-06-2024` can be two days. It would stay empty, with a warning.

## Changes an answer: ask the client

| # | Row | Issue | In the answers | Effect | Question |
|---|---|---|---|---|---|
| 10 | `T024` | Total amount is empty | Cost counted, revenue not | Questions 1, 4 and 5 miss 7,700 USD. FLAVOR margin is 67.3 %, not 68.1 % | Is it 7,700 USD (44 kg x 175)? |
| 11 | `P999` | Not in the products file | Category `UNKNOWN`, no margin | 5,400 USD without category | Which product is it? |
| 12 | `T048`, `T049`, `T050` | Sold before the launch date | Counted | 17,285 USD in doubt | Are the launch dates right? |
| 13 | `T011` | Two rows, different date and amount | First row counted | 85 USD | Which row is right? |
| 14 | `F052` | Ratings 6.0 and 5.2 | Not counted | One feedback less in questions 2 and 3 | Typo, or another scale? |
| 15 | `P033` | `-5` ingredients | Not counted | Question 3 | What is the real value? |

## Does not change the answers

| # | Row | Issue | Why |
|---|---|---|---|
| 16 | `P019` | No launch date | No question uses this column |
| 17 | `T083`, `F053` | No `customer_id` | No question uses this column |
| 18 | `F024` | No `quality_rating` | No question uses this column |
| 19 | `F031` | `would_reorder` is `MAYBE` | No question uses this column |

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
