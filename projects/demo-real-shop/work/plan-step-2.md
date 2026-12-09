=== RECIPES ===
wknd_delivery_rev_by_product_nov [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)
wknd_delivery_rev_by_product_dec [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)
wknd_instore_rev_by_product_nov [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(channel, =, in-store) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)
wknd_instore_rev_by_product_dec [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(channel, =, in-store) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(product, sum, revenue) | sort(revenue, asc)
wknd_delivery_units_nov [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | sum(units)
wknd_delivery_units_dec [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(channel, =, delivery) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | sum(units)
wkday_rev_by_channel_nov [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekday) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)
wkday_rev_by_channel_dec [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekday) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)
wknd_rev_by_channel_jan [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(date, >=, 2027-01-01) | filter(date, <=, 2027-01-31) | compute(revenue, units, *, price) | group_by(channel, sum, revenue)
wknd_rev_by_date_nov [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(date, >=, 2026-11-01) | filter(date, <=, 2026-11-30) | compute(revenue, units, *, price) | group_by(date, sum, revenue) | sort(date, asc)
wknd_rev_by_date_dec [input/shop-messy.xlsx#Sales]: filter(day_type, =, weekend) | filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | compute(revenue, units, *, price) | group_by(date, sum, revenue) | sort(date, asc)
last_date_dec [input/shop-messy.xlsx#Sales]: filter(date, >=, 2026-12-01) | filter(date, <=, 2026-12-31) | group_by(date, count, *) | sort(date, desc) | top(1)
=== CHANGES ===
wknd_delivery_product_rev_change: wknd_delivery_rev_by_product_dec - wknd_delivery_rev_by_product_nov
wknd_instore_product_rev_change: wknd_instore_rev_by_product_dec - wknd_instore_rev_by_product_nov
wknd_delivery_units_change: wknd_delivery_units_dec - wknd_delivery_units_nov
wkday_channel_rev_change: wkday_rev_by_channel_dec - wkday_rev_by_channel_nov
wknd_channel_rev_jan_change: wknd_rev_by_channel_jan - wknd_rev_by_channel_dec
=== CANNOT COMPUTE ===
None
=== PROMPT FOR STEP 2 ===
You are building step 2 of 2: the recommendation. Step 1 built output/index.html, the diagnosis page for "Weekend sales dropped in December. What is driving it, and what should I do about it?" Your job is to write output/recommendation.md and a complete new version of output/index.html that keeps everything step 1 delivered and adds two sections.

STRICT RULE ON NUMBERS: every number you show must be copied from a result file in work/results/. Never compute, derive, add, subtract, divide, average, round into a new figure, estimate or invent a number. That includes percentages, per-day figures, totals across rows and differences that are not in a "change" field. Rounding a copied value for display is allowed: money and prices to 2 decimals, units and day/date counts as whole numbers. Negative changes keep their minus sign. Never show raw float noise.

FILES TO READ (all in work/results/ unless noted):
- output/index.html (the current page; keep all of it).
- From step 1: wknd_rev_change.json, wknd_units_change.json, wkday_rev_change.json, days_change.json, wknd_days_change.json, wknd_product_rev_change.json, wknd_product_units_change.json, wknd_product_price_change.json, wknd_channel_rev_change.json, wknd_weekday_rev_change.json, rev_by_month_weekend.json, rev_by_month_weekday.json, data_cleaning.json. The single-month files behind them (wknd_rev_nov.json and the rest) may also be read.
- New for this step:
  - wknd_delivery_product_rev_change.json: weekend delivery revenue by product, Nov, Dec and change. It comes from wknd_delivery_rev_by_product_nov.json and wknd_delivery_rev_by_product_dec.json.
  - wknd_instore_product_rev_change.json: the same for in-store, from wknd_instore_rev_by_product_nov.json and wknd_instore_rev_by_product_dec.json.
  - wknd_delivery_units_change.json: weekend delivery units, Nov, Dec and change, from wknd_delivery_units_nov.json and wknd_delivery_units_dec.json.
  - wkday_channel_rev_change.json: weekday revenue by channel, Nov, Dec and change. It shows whether delivery also fell on weekdays.
  - wknd_channel_rev_jan_change.json: weekend revenue by channel, December and January 2027 and change (January minus December). It shows whether each channel came back in January. It comes from wknd_rev_by_channel_jan.json.
  - wknd_rev_by_date_nov.json and wknd_rev_by_date_dec.json: weekend revenue for each weekend date in the data, in date order.
  - last_date_dec.json: the latest December date in the data, in the single row's date field.
- Read the "notes" in every result file you use. If a sum left out rows with a missing price, say so in a plain note under the table that uses it, giving the count from the notes.

FILES TO WRITE:
1. output/recommendation.md
2. output/index.html: the complete new version under the same name. The hub keeps the old one in output/history/.

output/recommendation.md has exactly these four headings, in this order and nothing else as level-2 headings:
## Recommendation
## Why
## What would change this
## What the data cannot answer

Content:
- ## Recommendation: 2 to 4 plain sentences of action for the owner, based on where the numbers show the drop. At the time of planning, the results show these facts. Check each one against the files and use the file values:
  - Weekend revenue fell (wknd_rev_change) while weekday revenue rose (wkday_rev_change).
  - Weekend delivery fell most (wknd_channel_rev_change), then in-store. Takeaway barely moved.
  - Sunday fell more than Saturday.
  - Latte, Cold Brew and Drip Coffee fell most. Hot Chocolate rose.
  - Average prices barely moved.
  - January 2027 weekend revenue (rev_by_month_weekend) is back near the November level.
  Frame actions as things to check or try, not as fixes for a known cause. Examples: first check what was different about weekend delivery in December (delivery platform availability, opening hours, menu listing or delivery area on Saturdays and Sundays), using the delivery-by-product table to see which items fell there; look at in-store weekend staffing or hours on Sundays; keep current prices, since price changes were small. Only recommend a re-run once December is complete if the data shows December is incomplete (see below).
- ## Why: name the products, channels and day (Saturday/Sunday) that fell most, with their changes copied from the files. Say whether delivery also fell on weekdays (wkday_channel_rev_change). Say whether the weekend delivery drop sits in a few products or all of them (wknd_delivery_product_rev_change). Then say what happened in January (wknd_channel_rev_jan_change, rev_by_month_weekend). State plainly that average prices changed little: copy the smallest and largest change from wknd_product_price_change, shown to 2 decimals. State the data coverage: dates with sales Nov vs Dec (days_change), weekend dates with sales Nov vs Dec (wknd_days_change), and the latest December date (last_date_dec). Say that December has one fewer weekend date in the data than November, so part of the weekend total drop may come from that. Do not compute a per-day figure.
- December completeness: if the latest December date in last_date_dec is earlier than 2026-12-31, say December's data stops at that date and recommend re-running this comparison once December is complete. If it is 2026-12-31, do not call December incomplete, and correct the step-1 wording "December may not be complete yet" on the page to say the December data runs to that date. Separately, today is 2026-12-08. If the data holds December dates after 2026-12-08, or January 2027 dates (rev_by_month_weekend shows 2027-01), say plainly under "What would change this" that the file contains dates later than today, and the owner should confirm the dates in the file are correct before acting.
- ## What would change this: concrete things that would change the advice. Examples: the dates turn out to be wrong; a known delivery-platform or opening-hours change in December; the missing-price rows (from data_cleaning.json and the result notes) being concentrated on December weekends; December weekend revenue per weekend day being similar to November's once the owner looks at it (you may not compute this yourself).
- ## What the data cannot answer: name each of these: why customers bought less (customer reasons or motives); weather and local events; foot traffic or visitor counts; profit or margin, which needs subtracting costs from the Costs sheet from Sales revenue across the two sheets, and the recipe list cannot do that (Hot Chocolate also has no cost on file). Also name percentage changes and per-day averages, which were not computed.
- No customer motive or cause may be stated as fact. Use "the data shows" for numbers and "may", "could" or "worth checking" for explanations.

output/index.html: write the full page. Keep every step-1 section, number, table, sentence and style unchanged, except the one completeness sentence in "Days covered by the data" if the rule above says to correct it. The section order must be:
  1. "The headline" (unchanged)
  2. NEW "Recommendation": an h2 "Recommendation", then the same four headings as h3 elements, in the same order and with the same text as recommendation.md (## Recommendation becomes <h3>Recommendation</h3>, and so on).
  3. "Days covered by the data"
  4. "Which products moved on weekends"
  5. "Which channels moved on weekends"
  6. "Saturday vs Sunday"
  7. "Monthly trend"
  8. NEW "Looking closer at weekend delivery and in-store". It holds these tables, each with a one-line plain caption sentence:
     - Weekend delivery revenue by product: columns product, November, December, change, from wknd_delivery_product_rev_change. Sort by change, most negative first. Show "—" for a month where a product is missing.
     - Weekend delivery units: one row with November, December and change, from wknd_delivery_units_change.
     - Weekend in-store revenue by product: same columns, from wknd_instore_product_rev_change, sorted by change, most negative first.
     - Weekday revenue by channel: columns channel, November, December, change, from wkday_channel_rev_change.
     - Weekend revenue by channel, December vs January 2027: columns channel, December, January, change, from wknd_channel_rev_jan_change.
     - Weekend revenue by date: two small tables (November and December), columns date and revenue, from wknd_rev_by_date_nov and wknd_rev_by_date_dec, in date order.
     - Under them, one sentence giving the latest December date in the data, from last_date_dec.
  9. "About your data" (unchanged, still last)
Use the existing CSS classes (n, neg, pos, note). The page must be static HTML with no <script> tags, every number written into the markup, and no product name "Caffe Latte", "latte", "Capuccino" or "Cold brew" in any table.

Before finishing, check these. Every number in both files appears in a result file, rounded only for display. The four headings appear in the exact order in both files. Every earlier section is still present and in order.
=== END ===
