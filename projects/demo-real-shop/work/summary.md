# Summary

## Vision

Weekend sales dropped in December. What is driving it, and what should I do about it?

## Plan

Questions and answers:
- Q1: The Sales sheet has "Caffe Latte" (24 rows), "Latte" (169 rows) and "latte" (24 rows, to be merged into Latte); the Costs sheet has "Chai Latte" (1 row), which never appears on Sales. Is "Caffe Latte" (a) the same as "Latte", (b) the same as "Chai Latte", or (c) a separate product? A: (a) Caffe Latte is the same drink as Latte, so merge them. Chai Latte is a different drink.

1. Find what drove the December weekend drop and build the diagnosis page.
   - Reads: these result files. The hub computes all of them from input/shop-messy.xlsx#Sales after the SAME PRODUCT merges, which now include Caffe Latte into Latte. Monthly trend: work/results/rev_by_month_weekend.json and work/results/rev_by_month_weekday.json. Weekend totals: work/results/wknd_rev_nov.json, wknd_rev_dec.json, wknd_units_nov.json, wknd_units_dec.json. Weekday totals: wkday_rev_nov.json, wkday_rev_dec.json. Days in the data: wknd_days_nov.json, wknd_days_dec.json, days_nov.json, days_dec.json. Weekend splits for each month: wknd_rev_by_product_nov.json, wknd_rev_by_product_dec.json, wknd_units_by_product_nov.json, wknd_units_by_product_dec.json, wknd_price_by_product_nov.json, wknd_price_by_product_dec.json, wknd_rev_by_channel_nov.json, wknd_rev_by_channel_dec.json, wknd_rev_by_weekday_nov.json, wknd_rev_by_weekday_dec.json. Change files (December minus November): wknd_rev_change.json, wknd_units_change.json, wkday_rev_change.json, wknd_days_change.json, days_change.json, wknd_product_rev_change.json, wknd_product_units_change.json, wknd_product_price_change.json, wknd_channel_rev_change.json, wknd_weekday_rev_change.json. Also work/results/data_cleaning.json. All of these are in work/results/.
   - Computes: nothing in the builder. The hub computes every recipe listed under RECIPES and every change listed under CHANGES. Revenue is compute(revenue, units, *, price). Weekend means filter(day_type, =, weekend), and weekday means filter(day_type, =, weekday). November runs from 2026-11-01 to 2026-11-30 and December from 2026-12-01 to 2026-12-31. days_nov and days_dec count the distinct dates in the data for each month. They show whether December's data is complete or stops partway through the month (today is 2026-12-08). wknd_price_by_product_* is the plain average of the price column per product on weekend rows. It is not weighted by units.
   - Writes: output/index.html, static HTML with no <script> tags and every number written into the markup. Sections in this order:
     (a) "The headline": weekend revenue for November, December and the change (wknd_rev_*), weekend units for November, December and the change (wknd_units_*), and weekday revenue for November, December and the change (wkday_rev_*). The reader sees whether only weekends fell.
     (b) "Days covered by the data": a table with columns: measure, November, December, change. It has two rows. "Dates with sales" comes from days_nov, days_dec and days_change. "Weekend dates with sales" comes from wknd_days_nov, wknd_days_dec and wknd_days_change. Under the table, one plain sentence: if December has fewer dates than November, part of the drop may come from fewer days in the data. No ratio is computed.
     (c) "Which products moved on weekends": one table with columns: product, Nov weekend revenue, Dec weekend revenue, revenue change, Nov units, Dec units, unit change, Nov avg price, Dec avg price, price change. Revenue comes from wknd_product_rev_change, units from wknd_product_units_change, and prices from wknd_product_price_change. Sort it by revenue change, most negative first. Products in only one month show "—" for the missing month.
     (d) "Which channels moved on weekends": columns channel, Nov, Dec, change, from wknd_channel_rev_change. Sort by change, most negative first.
     (e) "Saturday vs Sunday": columns weekday, Nov, Dec, change, from wknd_weekday_rev_change.
     (f) "Monthly trend": one table with columns month, weekend revenue, weekday revenue, covering every month in rev_by_month_weekend and rev_by_month_weekday, in ascending month order.
     (g) "About your data": a short plain list copied from data_cleaning.json. It covers the duplicate rows removed (8), the text dates read (114) and unreadable (0), every merge with its reason (latte, Caffe Latte, Capuccino, Cold brew, Blueberry muffin), the rows with a missing price that drop out of revenue (14, and any counts in the result notes), and the names on one sheet only: Hot Chocolate is on Sales only, so it has no cost, and Chai Latte is on Costs only, with no sales.
     Money is shown with 2 decimals, prices with 2 decimals, and units and day counts as whole numbers. Negative changes keep their minus sign.
   - Checked by: the verifier compares every number on the page with its result file. The headline is checked against the wknd_rev_*, wknd_units_* and wkday_rev_* files and their change files. Section (b) is checked against the days_* and wknd_days_* files. Every row of (c), (d) and (e) is checked against its change file, and (f) against the two rev_by_month files. The checks also confirm the following:
     - all 7 sections are present, in order;
     - the product table is sorted by revenue change, ascending;
     - no product name "Caffe Latte", "latte", "Capuccino" or "Cold brew" appears in any table;
     - the page has no <script> tags;
     - every number on the page appears in a result file.
2. Recommendation.
   - Reads: output/index.html, every work/results file from step 1, and any extra results the step-2 planner asks for. For example: December weekend revenue by channel for the product that fell most, or its weekend units by date.
   - Computes: only the hub recipes named by the step-2 planner. The builder computes nothing.
   - Writes: output/recommendation.md with exactly these four headings, in this order: ## Recommendation, ## Why, ## What would change this, ## What the data cannot answer. The builder also adds a "Recommendation" section with the same four headings and text to output/index.html, placed after "The headline" and before "About your data". Every number is copied from a result file.
     - ## Why names the products, channels and days that fell most. It also says whether December's data covers fewer days or weekend dates than November's, and whether prices changed.
     - No customer motive is stated as fact.
     - If December's data is incomplete, the recommendation says to re-run the comparison once December is complete.
   - Checked by: the verifier checks that the four headings appear in that exact order in both files and that every number matches a result file. It also checks that "What the data cannot answer" names these missing pieces: customer reasons, weather and local events, foot traffic, and profit or margin, which needs subtraction across the Sales and Costs sheets.

## Steps

The plan has 2 steps. 2 of 2 passed and were promoted.

- Step 1: PASS. Promoted output/index.html. See work/verification-step-1.md.
- Step 2: PASS. Promoted output/index.html, output/recommendation.md. See work/verification-step-2.md. Not delivered because the recipe list cannot compute them: Weekend revenue per weekend day - The hub's Not-computed list names this. The page leaves it to the owner and does not derive it.; Percentage change November to December - The hub's Not-computed list names this, and the page shows none.; Profit or margin per product - The hub's Not-computed list names this. It is listed under "What the data cannot answer".; Units-weighted average price - The hub's Not-computed list names this. The page uses the plain average and says so.; Why customers bought less - The hub's Not-computed list names this. It is listed under "What the data cannot answer"..

## Models

Planner claude, builder claude, verifier claude (see work/models.md). Who handed what to whom is in work/conversation.md.
All three roles ran on Claude Code, as separate `claude -p` calls with different prompts. No other model checked this work.

## Computed by the hub

No data file was read by a model. The hub profiled them and ran these recipes in plain Python:

- profile: work/profile-shop-messy.json
- what the hub cleaned (duplicates, merges, missing values, text dates, names on one sheet only): work/results/data_cleaning.json
- step 1, rev_by_month_weekend: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | compute(revenue, units, *, price) | group_by(month(date), sum, revenue)` -> work/results/rev_by_month_weekend.json
- step 1, rev_by_month_weekday: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekday) | compute(revenue, units, *, price) | group_by(month(date), sum, revenue)` -> work/results/rev_by_month_weekday.json
- step 1, wknd_rev_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | sum(revenue)` -> work/results/wknd_rev_nov.json
- step 1, wknd_rev_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | sum(revenue)` -> work/results/wknd_rev_dec.json
- step 1, wknd_units_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | sum(units)` -> work/results/wknd_units_nov.json
- step 1, wknd_units_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | sum(units)` -> work/results/wknd_units_dec.json
- step 1, wkday_rev_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekday) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | sum(revenue)` -> work/results/wkday_rev_nov.json
- step 1, wkday_rev_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekday) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | sum(revenue)` -> work/results/wkday_rev_dec.json
- step 1, wknd_days_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | distinct(date)` -> work/results/wknd_days_nov.json
- step 1, wknd_days_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | distinct(date)` -> work/results/wknd_days_dec.json
- step 1, days_nov: `[input/shop-messy.xlsx#Sales] filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | distinct(date)` -> work/results/days_nov.json
- step 1, days_dec: `[input/shop-messy.xlsx#Sales] filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | distinct(date)` -> work/results/days_dec.json
- step 1, wknd_rev_by_product_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(product, sum, revenue)` -> work/results/wknd_rev_by_product_nov.json
- step 1, wknd_rev_by_product_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(product, sum, revenue)` -> work/results/wknd_rev_by_product_dec.json
- step 1, wknd_units_by_product_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | group_by(product, sum, units)` -> work/results/wknd_units_by_product_nov.json
- step 1, wknd_units_by_product_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | group_by(product, sum, units)` -> work/results/wknd_units_by_product_dec.json
- step 1, wknd_price_by_product_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | group_by(product, average, price)` -> work/results/wknd_price_by_product_nov.json
- step 1, wknd_price_by_product_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | group_by(product, average, price)` -> work/results/wknd_price_by_product_dec.json
- step 1, wknd_rev_by_channel_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)` -> work/results/wknd_rev_by_channel_nov.json
- step 1, wknd_rev_by_channel_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)` -> work/results/wknd_rev_by_channel_dec.json
- step 1, wknd_rev_by_weekday_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(weekday, sum, revenue)` -> work/results/wknd_rev_by_weekday_nov.json
- step 1, wknd_rev_by_weekday_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(weekday, sum, revenue)` -> work/results/wknd_rev_by_weekday_dec.json
- step 1, wknd_rev_change: `change: wknd_rev_dec - wknd_rev_nov` -> work/results/wknd_rev_change.json
- step 1, wknd_units_change: `change: wknd_units_dec - wknd_units_nov` -> work/results/wknd_units_change.json
- step 1, wkday_rev_change: `change: wkday_rev_dec - wkday_rev_nov` -> work/results/wkday_rev_change.json
- step 1, wknd_days_change: `change: wknd_days_dec - wknd_days_nov` -> work/results/wknd_days_change.json
- step 1, days_change: `change: days_dec - days_nov` -> work/results/days_change.json
- step 1, wknd_product_rev_change: `change: wknd_rev_by_product_dec - wknd_rev_by_product_nov` -> work/results/wknd_product_rev_change.json
- step 1, wknd_product_units_change: `change: wknd_units_by_product_dec - wknd_units_by_product_nov` -> work/results/wknd_product_units_change.json
- step 1, wknd_product_price_change: `change: wknd_price_by_product_dec - wknd_price_by_product_nov` -> work/results/wknd_product_price_change.json
- step 1, wknd_channel_rev_change: `change: wknd_rev_by_channel_dec - wknd_rev_by_channel_nov` -> work/results/wknd_channel_rev_change.json
- step 1, wknd_weekday_rev_change: `change: wknd_rev_by_weekday_dec - wknd_rev_by_weekday_nov` -> work/results/wknd_weekday_rev_change.json
- step 2, wknd_delivery_rev_by_product_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)` -> work/results/wknd_delivery_rev_by_product_nov.json
- step 2, wknd_delivery_rev_by_product_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)` -> work/results/wknd_delivery_rev_by_product_dec.json
- step 2, wknd_instore_rev_by_product_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(channel, =, in-store) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)` -> work/results/wknd_instore_rev_by_product_nov.json
- step 2, wknd_instore_rev_by_product_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(channel, =, in-store) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)` -> work/results/wknd_instore_rev_by_product_dec.json
- step 2, wknd_delivery_units_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | sum(units)` -> work/results/wknd_delivery_units_nov.json
- step 2, wknd_delivery_units_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | sum(units)` -> work/results/wknd_delivery_units_dec.json
- step 2, wkday_rev_by_channel_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekday) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)` -> work/results/wkday_rev_by_channel_nov.json
- step 2, wkday_rev_by_channel_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekday) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)` -> work/results/wkday_rev_by_channel_dec.json
- step 2, wknd_rev_by_channel_jan: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2027-01-01) | filter(date, <=, 2027-01-31) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)` -> work/results/wknd_rev_by_channel_jan.json
- step 2, wknd_rev_by_date_nov: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(date, sum, revenue) | sort(date, asc)` -> work/results/wknd_rev_by_date_nov.json
- step 2, wknd_rev_by_date_dec: `[input/shop-messy.xlsx#Sales] filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(date, sum, revenue) | sort(date, asc)` -> work/results/wknd_rev_by_date_dec.json
- step 2, last_date_dec: `[input/shop-messy.xlsx#Sales] filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | group_by(date, count, *) | sort(date, desc) | top(1)` -> work/results/last_date_dec.json
- step 2, wknd_delivery_product_rev_change: `change: wknd_delivery_rev_by_product_dec - wknd_delivery_rev_by_product_nov` -> work/results/wknd_delivery_product_rev_change.json
- step 2, wknd_instore_product_rev_change: `change: wknd_instore_rev_by_product_dec - wknd_instore_rev_by_product_nov` -> work/results/wknd_instore_product_rev_change.json
- step 2, wknd_delivery_units_change: `change: wknd_delivery_units_dec - wknd_delivery_units_nov` -> work/results/wknd_delivery_units_change.json
- step 2, wkday_channel_rev_change: `change: wkday_rev_by_channel_dec - wkday_rev_by_channel_nov` -> work/results/wkday_channel_rev_change.json
- step 2, wknd_channel_rev_jan_change: `change: wknd_rev_by_channel_jan - wknd_rev_by_channel_dec` -> work/results/wknd_channel_rev_jan_change.json

## Not computed

- Cannot compute weekend revenue per weekend day (revenue divided by number of days) with the recipe list
- Cannot compute percentage change between November and December with the recipe list
- Cannot compute profit or margin per product (revenue minus cost, joined across Sales and Costs) with the recipe list
- Cannot compute units-weighted average price per product (revenue divided by units) with the recipe list
- Cannot compute why customers bought less on December weekends with the recipe list

## Output files

- output/index.html
- output/recommendation.md
