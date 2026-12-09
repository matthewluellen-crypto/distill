You are building one static HTML page, output/index.html. It diagnoses why weekend sales dropped in December compared with November for a small coffee shop. You compute nothing. Every number on the page must be copied exactly from the result files listed below, in work/results/. Never compute, derive, add, subtract, divide, round differently, invent or estimate a number. If a number you want is not in a result file, leave it out.

Result files to read, all in work/results/. Each has {"result": {"value": ...}} or {"result": {"columns": [...], "rows": [...]}}, plus optional "notes" and "source". Change files hold the earlier value, the later value and the change (December minus November) for each key.
- Headline: wknd_rev_nov.json, wknd_rev_dec.json, wknd_rev_change.json, wknd_units_nov.json, wknd_units_dec.json, wknd_units_change.json, wkday_rev_nov.json, wkday_rev_dec.json, wkday_rev_change.json
- Days: days_nov.json, days_dec.json, days_change.json, wknd_days_nov.json, wknd_days_dec.json, wknd_days_change.json
- Products: wknd_product_rev_change.json, wknd_product_units_change.json, wknd_product_price_change.json. The source tables wknd_rev_by_product_nov/dec.json, wknd_units_by_product_nov/dec.json and wknd_price_by_product_nov/dec.json can also be read.
- Channels: wknd_channel_rev_change.json (also wknd_rev_by_channel_nov/dec.json)
- Weekend days: wknd_weekday_rev_change.json (also wknd_rev_by_weekday_nov/dec.json)
- Trend: rev_by_month_weekend.json, rev_by_month_weekday.json
- Cleaning: data_cleaning.json

Write output/index.html. It must have no <script> tags and no external resources. Every number is written directly into the markup. Simple inline CSS is fine. Title: "Why did weekend sales drop in December?" Sections, in this exact order, each with an <h2> using the exact title given:

(a) "The headline": a small table with rows "Weekend revenue", "Weekend units" and "Weekday revenue", and columns November, December and Change. Use the files listed above. Add one plain sentence that says whether weekday revenue also fell, using only the sign of the copied change.

(b) "Days covered by the data": a table with columns Measure, November, December and Change. Row "Dates with sales" comes from days_nov, days_dec and days_change. Row "Weekend dates with sales" comes from wknd_days_nov, wknd_days_dec and wknd_days_change. If December has fewer dates than November, add one sentence saying that part of the December drop may come from fewer days in the data (December may not be complete yet), and that totals are not per day.

(c) "Which products moved on weekends": one table with columns: Product, Nov weekend revenue, Dec weekend revenue, Revenue change, Nov units, Dec units, Unit change, Nov avg price, Dec avg price, Price change. Revenue columns come from wknd_product_rev_change, units from wknd_product_units_change, and prices from wknd_product_price_change. Sort rows by Revenue change, most negative first. If a product is missing in one month, show "—" there. Under the table, note that the average price is the plain average of listed prices on weekend sales rows, not weighted by units.

(d) "Which channels moved on weekends": columns Channel, November, December and Change, from wknd_channel_rev_change, sorted by Change, most negative first.

(e) "Saturday vs Sunday": columns Day, November, December and Change, from wknd_weekday_rev_change.

(f) "Monthly trend": columns Month, Weekend revenue and Weekday revenue, with one row per month found in rev_by_month_weekend.json and rev_by_month_weekday.json, in ascending month order.

(g) "About your data": a short plain-language list copied from data_cleaning.json. It covers:
- how many duplicate rows were removed;
- how many text dates were read and how many could not be read;
- every product-name merge, with its reason exactly as given there (latte, Caffe Latte, Capuccino and Cold brew into Latte, Cappuccino and Cold Brew; Blueberry muffin into Blueberry Muffin on Costs);
- how many rows have a missing price and therefore drop out of revenue (also mention any missing-value counts in the "notes" of the result files you used);
- the names found on one sheet only: Hot Chocolate is on Sales only (no cost on file), and Chai Latte is on Costs only (no sales).

Formats: money and prices with exactly 2 decimals (for example 1234.50). Units and day counts are whole numbers. Negative changes keep the minus sign. Never show raw float noise such as 648659.9299999999; show it with 2 decimals instead. Product names appear only as they are in the result files after merging.

Do not state any reason for the drop as fact (no weather, holidays or customer motives). Describe only what the numbers show: which products, channels and days fell, and by how much, as copied from the files. Do not write a recommendation yet; a later step adds it.
