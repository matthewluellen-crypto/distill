# Answer-key check

Written by tests/check_answer_key.py, a script, not a model, on 2026-12-09 03:58:00. Every number in work/results/*.json compared with tests/messy_answer_key.json (the recipe of each result evaluated by this script over the key's clean rows).

Result files: 50. Numbers compared: 426. Mismatches: 0.

**Result: PASS, every number matches the answer key**

| Result file | What | In the result file | Answer key | |
|---|---|---|---|---|
| data_cleaning.json | Sales: rows_in_file | 1488 | 1488 | OK |
| data_cleaning.json | Sales: duplicate_rows_removed | 8 | 8 | OK |
| data_cleaning.json | Sales: rows_after_cleaning | 1480 | 1480 | OK |
| data_cleaning.json | Sales: text_dates_parsed | 114 | 114 | OK |
| data_cleaning.json | Sales: text_dates_unreadable | 0 | 0 | OK |
| data_cleaning.json | Sales: rows with missing values | {'price': 14} | {'price': 14} | OK |
| data_cleaning.json | Costs: rows_in_file | 7 | 7 | OK |
| data_cleaning.json | Costs: duplicate_rows_removed | 0 | 0 | OK |
| data_cleaning.json | Costs: rows_after_cleaning | 7 | 7 | OK |
| data_cleaning.json | Costs: text_dates_parsed | 0 | 0 | OK |
| data_cleaning.json | Costs: text_dates_unreadable | 0 | 0 | OK |
| data_cleaning.json | Costs: rows with missing values | {} | {} | OK |
| data_cleaning.json | names on one sheet only, after merging | {'product': {'Sales': ['Hot Chocolate'], 'Costs': ['Chai Latte']}} | {'product': {'Sales': ['Hot Chocolate'], 'Costs': ['Chai Latte']}} | OK |
| data_cleaning.json | merge latte = Latte: rows renamed | 24 | 24 | OK |
| data_cleaning.json | merge Caffe Latte = Latte: rows renamed | 24 | 24 | OK |
| data_cleaning.json | merge Capuccino = Cappuccino: rows renamed | 29 | 29 | OK |
| data_cleaning.json | merge Cold brew = Cold Brew: rows renamed | 41 | 41 | OK |
| data_cleaning.json | merge Blueberry muffin = Blueberry Muffin: rows renamed | 1 | 1 | OK |
| data_cleaning.json | variant Caffe Latte is counted as Latte | Latte | a spelling of Latte | OK |
| data_cleaning.json | variant Latte is counted as Latte | Latte | a spelling of Latte | OK |
| data_cleaning.json | variant latte is counted as Latte | Latte | a spelling of Latte | OK |
| data_cleaning.json | variant Cappuccino is counted as Cappuccino | Cappuccino | a spelling of Cappuccino | OK |
| data_cleaning.json | variant Capuccino is counted as Cappuccino | Cappuccino | a spelling of Cappuccino | OK |
| data_cleaning.json | variant Cold Brew is counted as Cold Brew | Cold Brew | a spelling of Cold Brew | OK |
| data_cleaning.json | variant Cold brew is counted as Cold Brew | Cold Brew | a spelling of Cold Brew | OK |
| data_cleaning.json | variant Blueberry Muffin is counted as Blueberry Muffin | Blueberry Muffin | a spelling of Blueberry Muffin | OK |
| data_cleaning.json | variant Blueberry muffin is counted as Blueberry Muffin | Blueberry Muffin | a spelling of Blueberry Muffin | OK |
| days_change.json | earlier | 30 | 30 | OK |
| days_change.json | later | 30 | 30 | OK |
| days_change.json | change | 0 | 0 | OK |
| days_dec.json | rows scanned | 1480 | 1480 | OK |
| days_dec.json | rows matched | 490 | 490 | OK |
| days_dec.json | value | 30 | 30 | OK |
| days_nov.json | rows scanned | 1480 | 1480 | OK |
| days_nov.json | rows matched | 488 | 488 | OK |
| days_nov.json | value | 30 | 30 | OK |
| last_date_dec.json | rows scanned | 1480 | 1480 | OK |
| last_date_dec.json | rows matched | 490 | 490 | OK |
| last_date_dec.json | groups | 30 | 30 | OK |
| last_date_dec.json | date=2026-12-31 count | 18 | 18 | OK |
| last_date_dec.json | rows sorted by date desc | in order | in order | OK |
| rev_by_month_weekday.json | rows scanned | 1480 | 1480 | OK |
| rev_by_month_weekday.json | rows matched | 1042 | 1042 | OK |
| rev_by_month_weekday.json | groups | 3 | 3 | OK |
| rev_by_month_weekday.json | month=2026-11 revenue | 9393.5 | 9393.5 | OK |
| rev_by_month_weekday.json | month=2026-12 revenue | 9682.75 | 9682.75 | OK |
| rev_by_month_weekday.json | month=2027-01 revenue | 8967.5 | 8967.5 | OK |
| rev_by_month_weekday.json | note: rows with no revenue | 8 | 8 | OK |
| rev_by_month_weekend.json | rows scanned | 1480 | 1480 | OK |
| rev_by_month_weekend.json | rows matched | 438 | 438 | OK |
| rev_by_month_weekend.json | groups | 3 | 3 | OK |
| rev_by_month_weekend.json | month=2026-11 revenue | 5832.75 | 5832.75 | OK |
| rev_by_month_weekend.json | month=2026-12 revenue | 3529.75 | 3529.75 | OK |
| rev_by_month_weekend.json | month=2027-01 revenue | 5319.25 | 5319.25 | OK |
| rev_by_month_weekend.json | note: rows with no revenue | 6 | 6 | OK |
| wkday_channel_rev_change.json | channel=takeaway wkday_rev_by_channel_nov | 3064.25 | 3064.25 | OK |
| wkday_channel_rev_change.json | channel=takeaway wkday_rev_by_channel_dec | 3105.5 | 3105.5 | OK |
| wkday_channel_rev_change.json | channel=takeaway change | 41.25 | 41.25 | OK |
| wkday_channel_rev_change.json | channel=delivery wkday_rev_by_channel_nov | 2283.5 | 2283.5 | OK |
| wkday_channel_rev_change.json | channel=delivery wkday_rev_by_channel_dec | 2333.75 | 2333.75 | OK |
| wkday_channel_rev_change.json | channel=delivery change | 50.25 | 50.25 | OK |
| wkday_channel_rev_change.json | channel=in-store wkday_rev_by_channel_nov | 4045.75 | 4045.75 | OK |
| wkday_channel_rev_change.json | channel=in-store wkday_rev_by_channel_dec | 4243.5 | 4243.5 | OK |
| wkday_channel_rev_change.json | channel=in-store change | 197.75 | 197.75 | OK |
| wkday_rev_by_channel_dec.json | rows scanned | 1480 | 1480 | OK |
| wkday_rev_by_channel_dec.json | rows matched | 360 | 360 | OK |
| wkday_rev_by_channel_dec.json | groups | 3 | 3 | OK |
| wkday_rev_by_channel_dec.json | channel=delivery revenue | 2333.75 | 2333.75 | OK |
| wkday_rev_by_channel_dec.json | channel=in-store revenue | 4243.5 | 4243.5 | OK |
| wkday_rev_by_channel_dec.json | channel=takeaway revenue | 3105.5 | 3105.5 | OK |
| wkday_rev_by_channel_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wkday_rev_by_channel_nov.json | rows scanned | 1480 | 1480 | OK |
| wkday_rev_by_channel_nov.json | rows matched | 343 | 343 | OK |
| wkday_rev_by_channel_nov.json | groups | 3 | 3 | OK |
| wkday_rev_by_channel_nov.json | channel=delivery revenue | 2283.5 | 2283.5 | OK |
| wkday_rev_by_channel_nov.json | channel=in-store revenue | 4045.75 | 4045.75 | OK |
| wkday_rev_by_channel_nov.json | channel=takeaway revenue | 3064.25 | 3064.25 | OK |
| wkday_rev_by_channel_nov.json | note: rows with no revenue | 4 | 4 | OK |
| wkday_rev_change.json | earlier | 9393.5 | 9393.5 | OK |
| wkday_rev_change.json | later | 9682.75 | 9682.75 | OK |
| wkday_rev_change.json | change | 289.25 | 289.25 | OK |
| wkday_rev_dec.json | rows scanned | 1480 | 1480 | OK |
| wkday_rev_dec.json | rows matched | 360 | 360 | OK |
| wkday_rev_dec.json | value | 9682.75 | 9682.75 | OK |
| wkday_rev_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wkday_rev_nov.json | rows scanned | 1480 | 1480 | OK |
| wkday_rev_nov.json | rows matched | 343 | 343 | OK |
| wkday_rev_nov.json | value | 9393.5 | 9393.5 | OK |
| wkday_rev_nov.json | note: rows with no revenue | 4 | 4 | OK |
| wknd_channel_rev_change.json | channel=delivery wknd_rev_by_channel_nov | 1962.75 | 1962.75 | OK |
| wknd_channel_rev_change.json | channel=delivery wknd_rev_by_channel_dec | 599.5 | 599.5 | OK |
| wknd_channel_rev_change.json | channel=delivery change | -1363.25 | -1363.25 | OK |
| wknd_channel_rev_change.json | channel=in-store wknd_rev_by_channel_nov | 2520.75 | 2520.75 | OK |
| wknd_channel_rev_change.json | channel=in-store wknd_rev_by_channel_dec | 1620.5 | 1620.5 | OK |
| wknd_channel_rev_change.json | channel=in-store change | -900.25 | -900.25 | OK |
| wknd_channel_rev_change.json | channel=takeaway wknd_rev_by_channel_nov | 1349.25 | 1349.25 | OK |
| wknd_channel_rev_change.json | channel=takeaway wknd_rev_by_channel_dec | 1309.75 | 1309.75 | OK |
| wknd_channel_rev_change.json | channel=takeaway change | -39.5 | -39.5 | OK |
| wknd_channel_rev_jan_change.json | channel=takeaway wknd_rev_by_channel_dec | 1309.75 | 1309.75 | OK |
| wknd_channel_rev_jan_change.json | channel=takeaway wknd_rev_by_channel_jan | 1426.75 | 1426.75 | OK |
| wknd_channel_rev_jan_change.json | channel=takeaway change | 117 | 117 | OK |
| wknd_channel_rev_jan_change.json | channel=in-store wknd_rev_by_channel_dec | 1620.5 | 1620.5 | OK |
| wknd_channel_rev_jan_change.json | channel=in-store wknd_rev_by_channel_jan | 2395 | 2395 | OK |
| wknd_channel_rev_jan_change.json | channel=in-store change | 774.5 | 774.5 | OK |
| wknd_channel_rev_jan_change.json | channel=delivery wknd_rev_by_channel_dec | 599.5 | 599.5 | OK |
| wknd_channel_rev_jan_change.json | channel=delivery wknd_rev_by_channel_jan | 1497.5 | 1497.5 | OK |
| wknd_channel_rev_jan_change.json | channel=delivery change | 898 | 898 | OK |
| wknd_days_change.json | earlier | 9 | 9 | OK |
| wknd_days_change.json | later | 8 | 8 | OK |
| wknd_days_change.json | change | -1 | -1 | OK |
| wknd_days_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_days_dec.json | rows matched | 130 | 130 | OK |
| wknd_days_dec.json | value | 8 | 8 | OK |
| wknd_days_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_days_nov.json | rows matched | 145 | 145 | OK |
| wknd_days_nov.json | value | 9 | 9 | OK |
| wknd_delivery_product_rev_change.json | product=Latte wknd_delivery_rev_by_product_nov | 588 | 588 | OK |
| wknd_delivery_product_rev_change.json | product=Latte wknd_delivery_rev_by_product_dec | 204.75 | 204.75 | OK |
| wknd_delivery_product_rev_change.json | product=Latte change | -383.25 | -383.25 | OK |
| wknd_delivery_product_rev_change.json | product=Cappuccino wknd_delivery_rev_by_product_nov | 380 | 380 | OK |
| wknd_delivery_product_rev_change.json | product=Cappuccino wknd_delivery_rev_by_product_dec | 105 | 105 | OK |
| wknd_delivery_product_rev_change.json | product=Cappuccino change | -275 | -275 | OK |
| wknd_delivery_product_rev_change.json | product=Cold Brew wknd_delivery_rev_by_product_nov | 218.5 | 218.5 | OK |
| wknd_delivery_product_rev_change.json | product=Cold Brew wknd_delivery_rev_by_product_dec | 33.25 | 33.25 | OK |
| wknd_delivery_product_rev_change.json | product=Cold Brew change | -185.25 | -185.25 | OK |
| wknd_delivery_product_rev_change.json | product=Drip Coffee wknd_delivery_rev_by_product_nov | 241.5 | 241.5 | OK |
| wknd_delivery_product_rev_change.json | product=Drip Coffee wknd_delivery_rev_by_product_dec | 66.5 | 66.5 | OK |
| wknd_delivery_product_rev_change.json | product=Drip Coffee change | -175 | -175 | OK |
| wknd_delivery_product_rev_change.json | product=Croissant wknd_delivery_rev_by_product_nov | 228 | 228 | OK |
| wknd_delivery_product_rev_change.json | product=Croissant wknd_delivery_rev_by_product_dec | 88 | 88 | OK |
| wknd_delivery_product_rev_change.json | product=Croissant change | -140 | -140 | OK |
| wknd_delivery_product_rev_change.json | product=Blueberry Muffin wknd_delivery_rev_by_product_nov | 176.25 | 176.25 | OK |
| wknd_delivery_product_rev_change.json | product=Blueberry Muffin wknd_delivery_rev_by_product_dec | 52.5 | 52.5 | OK |
| wknd_delivery_product_rev_change.json | product=Blueberry Muffin change | -123.75 | -123.75 | OK |
| wknd_delivery_product_rev_change.json | product=Hot Chocolate wknd_delivery_rev_by_product_nov | 130.5 | 130.5 | OK |
| wknd_delivery_product_rev_change.json | product=Hot Chocolate wknd_delivery_rev_by_product_dec | 49.5 | 49.5 | OK |
| wknd_delivery_product_rev_change.json | product=Hot Chocolate change | -81 | -81 | OK |
| wknd_delivery_rev_by_product_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_delivery_rev_by_product_dec.json | rows matched | 45 | 45 | OK |
| wknd_delivery_rev_by_product_dec.json | groups | 7 | 7 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Cold Brew revenue | 33.25 | 33.25 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Hot Chocolate revenue | 49.5 | 49.5 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Blueberry Muffin revenue | 52.5 | 52.5 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Drip Coffee revenue | 66.5 | 66.5 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Croissant revenue | 88 | 88 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Cappuccino revenue | 105 | 105 | OK |
| wknd_delivery_rev_by_product_dec.json | product=Latte revenue | 204.75 | 204.75 | OK |
| wknd_delivery_rev_by_product_dec.json | rows sorted by revenue asc | in order | in order | OK |
| wknd_delivery_rev_by_product_dec.json | note: rows with no revenue | 1 | 1 | OK |
| wknd_delivery_rev_by_product_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_delivery_rev_by_product_nov.json | rows matched | 51 | 51 | OK |
| wknd_delivery_rev_by_product_nov.json | groups | 7 | 7 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Hot Chocolate revenue | 130.5 | 130.5 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Blueberry Muffin revenue | 176.25 | 176.25 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Cold Brew revenue | 218.5 | 218.5 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Croissant revenue | 228 | 228 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Drip Coffee revenue | 241.5 | 241.5 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Cappuccino revenue | 380 | 380 | OK |
| wknd_delivery_rev_by_product_nov.json | product=Latte revenue | 588 | 588 | OK |
| wknd_delivery_rev_by_product_nov.json | rows sorted by revenue asc | in order | in order | OK |
| wknd_delivery_rev_by_product_nov.json | note: rows with no revenue | 1 | 1 | OK |
| wknd_delivery_units_change.json | earlier | 443 | 443 | OK |
| wknd_delivery_units_change.json | later | 135 | 135 | OK |
| wknd_delivery_units_change.json | change | -308 | -308 | OK |
| wknd_delivery_units_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_delivery_units_dec.json | rows matched | 45 | 45 | OK |
| wknd_delivery_units_dec.json | value | 135 | 135 | OK |
| wknd_delivery_units_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_delivery_units_nov.json | rows matched | 51 | 51 | OK |
| wknd_delivery_units_nov.json | value | 443 | 443 | OK |
| wknd_instore_product_rev_change.json | product=Drip Coffee wknd_instore_rev_by_product_nov | 447 | 447 | OK |
| wknd_instore_product_rev_change.json | product=Drip Coffee wknd_instore_rev_by_product_dec | 141 | 141 | OK |
| wknd_instore_product_rev_change.json | product=Drip Coffee change | -306 | -306 | OK |
| wknd_instore_product_rev_change.json | product=Cold Brew wknd_instore_rev_by_product_nov | 395.25 | 395.25 | OK |
| wknd_instore_product_rev_change.json | product=Cold Brew wknd_instore_rev_by_product_dec | 102 | 102 | OK |
| wknd_instore_product_rev_change.json | product=Cold Brew change | -293.25 | -293.25 | OK |
| wknd_instore_product_rev_change.json | product=Latte wknd_instore_rev_by_product_nov | 831.25 | 831.25 | OK |
| wknd_instore_product_rev_change.json | product=Latte wknd_instore_rev_by_product_dec | 560.5 | 560.5 | OK |
| wknd_instore_product_rev_change.json | product=Latte change | -270.75 | -270.75 | OK |
| wknd_instore_product_rev_change.json | product=Cappuccino wknd_instore_rev_by_product_nov | 405 | 405 | OK |
| wknd_instore_product_rev_change.json | product=Cappuccino wknd_instore_rev_by_product_dec | 373.5 | 373.5 | OK |
| wknd_instore_product_rev_change.json | product=Cappuccino change | -31.5 | -31.5 | OK |
| wknd_instore_product_rev_change.json | product=Croissant wknd_instore_rev_by_product_nov | 210 | 210 | OK |
| wknd_instore_product_rev_change.json | product=Croissant wknd_instore_rev_by_product_dec | 178.5 | 178.5 | OK |
| wknd_instore_product_rev_change.json | product=Croissant change | -31.5 | -31.5 | OK |
| wknd_instore_product_rev_change.json | product=Blueberry Muffin wknd_instore_rev_by_product_nov | 120.25 | 120.25 | OK |
| wknd_instore_product_rev_change.json | product=Blueberry Muffin wknd_instore_rev_by_product_dec | 117 | 117 | OK |
| wknd_instore_product_rev_change.json | product=Blueberry Muffin change | -3.25 | -3.25 | OK |
| wknd_instore_product_rev_change.json | product=Hot Chocolate wknd_instore_rev_by_product_nov | 112 | 112 | OK |
| wknd_instore_product_rev_change.json | product=Hot Chocolate wknd_instore_rev_by_product_dec | 148 | 148 | OK |
| wknd_instore_product_rev_change.json | product=Hot Chocolate change | 36 | 36 | OK |
| wknd_instore_rev_by_product_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_instore_rev_by_product_dec.json | rows matched | 37 | 37 | OK |
| wknd_instore_rev_by_product_dec.json | groups | 7 | 7 | OK |
| wknd_instore_rev_by_product_dec.json | product=Cold Brew revenue | 102 | 102 | OK |
| wknd_instore_rev_by_product_dec.json | product=Blueberry Muffin revenue | 117 | 117 | OK |
| wknd_instore_rev_by_product_dec.json | product=Drip Coffee revenue | 141 | 141 | OK |
| wknd_instore_rev_by_product_dec.json | product=Hot Chocolate revenue | 148 | 148 | OK |
| wknd_instore_rev_by_product_dec.json | product=Croissant revenue | 178.5 | 178.5 | OK |
| wknd_instore_rev_by_product_dec.json | product=Cappuccino revenue | 373.5 | 373.5 | OK |
| wknd_instore_rev_by_product_dec.json | product=Latte revenue | 560.5 | 560.5 | OK |
| wknd_instore_rev_by_product_dec.json | rows sorted by revenue asc | in order | in order | OK |
| wknd_instore_rev_by_product_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_instore_rev_by_product_nov.json | rows matched | 48 | 48 | OK |
| wknd_instore_rev_by_product_nov.json | groups | 7 | 7 | OK |
| wknd_instore_rev_by_product_nov.json | product=Hot Chocolate revenue | 112 | 112 | OK |
| wknd_instore_rev_by_product_nov.json | product=Blueberry Muffin revenue | 120.25 | 120.25 | OK |
| wknd_instore_rev_by_product_nov.json | product=Croissant revenue | 210 | 210 | OK |
| wknd_instore_rev_by_product_nov.json | product=Cold Brew revenue | 395.25 | 395.25 | OK |
| wknd_instore_rev_by_product_nov.json | product=Cappuccino revenue | 405 | 405 | OK |
| wknd_instore_rev_by_product_nov.json | product=Drip Coffee revenue | 447 | 447 | OK |
| wknd_instore_rev_by_product_nov.json | product=Latte revenue | 831.25 | 831.25 | OK |
| wknd_instore_rev_by_product_nov.json | rows sorted by revenue asc | in order | in order | OK |
| wknd_price_by_product_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_price_by_product_dec.json | rows matched | 130 | 130 | OK |
| wknd_price_by_product_dec.json | groups | 7 | 7 | OK |
| wknd_price_by_product_dec.json | product=Blueberry Muffin price | 3.455882 | 3.455882 | OK |
| wknd_price_by_product_dec.json | product=Cappuccino price | 4.657895 | 4.657895 | OK |
| wknd_price_by_product_dec.json | product=Cold Brew price | 4.425 | 4.425 | OK |
| wknd_price_by_product_dec.json | product=Croissant price | 3.694444 | 3.694444 | OK |
| wknd_price_by_product_dec.json | product=Drip Coffee price | 3.142857 | 3.142857 | OK |
| wknd_price_by_product_dec.json | product=Hot Chocolate price | 4.147059 | 4.147059 | OK |
| wknd_price_by_product_dec.json | product=Latte price | 4.931818 | 4.931818 | OK |
| wknd_price_by_product_dec.json | note: rows with no price | 3 | 3 | OK |
| wknd_price_by_product_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_price_by_product_nov.json | rows matched | 145 | 145 | OK |
| wknd_price_by_product_nov.json | groups | 7 | 7 | OK |
| wknd_price_by_product_nov.json | product=Blueberry Muffin price | 3.440476 | 3.440476 | OK |
| wknd_price_by_product_nov.json | product=Cappuccino price | 4.7 | 4.7 | OK |
| wknd_price_by_product_nov.json | product=Cold Brew price | 4.407895 | 4.407895 | OK |
| wknd_price_by_product_nov.json | product=Croissant price | 3.675 | 3.675 | OK |
| wknd_price_by_product_nov.json | product=Drip Coffee price | 3.130435 | 3.130435 | OK |
| wknd_price_by_product_nov.json | product=Hot Chocolate price | 4.222222 | 4.222222 | OK |
| wknd_price_by_product_nov.json | product=Latte price | 4.909091 | 4.909091 | OK |
| wknd_price_by_product_nov.json | note: rows with no price | 2 | 2 | OK |
| wknd_product_price_change.json | product=Hot Chocolate wknd_price_by_product_nov | 4.222222 | 4.222222 | OK |
| wknd_product_price_change.json | product=Hot Chocolate wknd_price_by_product_dec | 4.147059 | 4.147059 | OK |
| wknd_product_price_change.json | product=Hot Chocolate change | -0.075163 | -0.075163 | OK |
| wknd_product_price_change.json | product=Cappuccino wknd_price_by_product_nov | 4.7 | 4.7 | OK |
| wknd_product_price_change.json | product=Cappuccino wknd_price_by_product_dec | 4.657895 | 4.657895 | OK |
| wknd_product_price_change.json | product=Cappuccino change | -0.042105 | -0.042105 | OK |
| wknd_product_price_change.json | product=Drip Coffee wknd_price_by_product_nov | 3.130435 | 3.130435 | OK |
| wknd_product_price_change.json | product=Drip Coffee wknd_price_by_product_dec | 3.142857 | 3.142857 | OK |
| wknd_product_price_change.json | product=Drip Coffee change | 0.012422 | 0.012422 | OK |
| wknd_product_price_change.json | product=Blueberry Muffin wknd_price_by_product_nov | 3.440476 | 3.440476 | OK |
| wknd_product_price_change.json | product=Blueberry Muffin wknd_price_by_product_dec | 3.455882 | 3.455882 | OK |
| wknd_product_price_change.json | product=Blueberry Muffin change | 0.015406 | 0.015406 | OK |
| wknd_product_price_change.json | product=Cold Brew wknd_price_by_product_nov | 4.407895 | 4.407895 | OK |
| wknd_product_price_change.json | product=Cold Brew wknd_price_by_product_dec | 4.425 | 4.425 | OK |
| wknd_product_price_change.json | product=Cold Brew change | 0.017105 | 0.017105 | OK |
| wknd_product_price_change.json | product=Croissant wknd_price_by_product_nov | 3.675 | 3.675 | OK |
| wknd_product_price_change.json | product=Croissant wknd_price_by_product_dec | 3.694444 | 3.694444 | OK |
| wknd_product_price_change.json | product=Croissant change | 0.019444 | 0.019444 | OK |
| wknd_product_price_change.json | product=Latte wknd_price_by_product_nov | 4.909091 | 4.909091 | OK |
| wknd_product_price_change.json | product=Latte wknd_price_by_product_dec | 4.931818 | 4.931818 | OK |
| wknd_product_price_change.json | product=Latte change | 0.022727 | 0.022727 | OK |
| wknd_product_rev_change.json | product=Latte wknd_rev_by_product_nov | 1832.5 | 1832.5 | OK |
| wknd_product_rev_change.json | product=Latte wknd_rev_by_product_dec | 1230.75 | 1230.75 | OK |
| wknd_product_rev_change.json | product=Latte change | -601.75 | -601.75 | OK |
| wknd_product_rev_change.json | product=Cold Brew wknd_rev_by_product_nov | 749.75 | 749.75 | OK |
| wknd_product_rev_change.json | product=Cold Brew wknd_rev_by_product_dec | 216 | 216 | OK |
| wknd_product_rev_change.json | product=Cold Brew change | -533.75 | -533.75 | OK |
| wknd_product_rev_change.json | product=Drip Coffee wknd_rev_by_product_nov | 940.5 | 940.5 | OK |
| wknd_product_rev_change.json | product=Drip Coffee wknd_rev_by_product_dec | 408.5 | 408.5 | OK |
| wknd_product_rev_change.json | product=Drip Coffee change | -532 | -532 | OK |
| wknd_product_rev_change.json | product=Cappuccino wknd_rev_by_product_nov | 969.5 | 969.5 | OK |
| wknd_product_rev_change.json | product=Cappuccino wknd_rev_by_product_dec | 690 | 690 | OK |
| wknd_product_rev_change.json | product=Cappuccino change | -279.5 | -279.5 | OK |
| wknd_product_rev_change.json | product=Croissant wknd_rev_by_product_nov | 616.5 | 616.5 | OK |
| wknd_product_rev_change.json | product=Croissant wknd_rev_by_product_dec | 392.5 | 392.5 | OK |
| wknd_product_rev_change.json | product=Croissant change | -224 | -224 | OK |
| wknd_product_rev_change.json | product=Blueberry Muffin wknd_rev_by_product_nov | 413.5 | 413.5 | OK |
| wknd_product_rev_change.json | product=Blueberry Muffin wknd_rev_by_product_dec | 234.5 | 234.5 | OK |
| wknd_product_rev_change.json | product=Blueberry Muffin change | -179 | -179 | OK |
| wknd_product_rev_change.json | product=Hot Chocolate wknd_rev_by_product_nov | 310.5 | 310.5 | OK |
| wknd_product_rev_change.json | product=Hot Chocolate wknd_rev_by_product_dec | 357.5 | 357.5 | OK |
| wknd_product_rev_change.json | product=Hot Chocolate change | 47 | 47 | OK |
| wknd_product_units_change.json | product=Drip Coffee wknd_units_by_product_nov | 302 | 302 | OK |
| wknd_product_units_change.json | product=Drip Coffee wknd_units_by_product_dec | 133 | 133 | OK |
| wknd_product_units_change.json | product=Drip Coffee change | -169 | -169 | OK |
| wknd_product_units_change.json | product=Latte wknd_units_by_product_nov | 374 | 374 | OK |
| wknd_product_units_change.json | product=Latte wknd_units_by_product_dec | 255 | 255 | OK |
| wknd_product_units_change.json | product=Latte change | -119 | -119 | OK |
| wknd_product_units_change.json | product=Cold Brew wknd_units_by_product_nov | 171 | 171 | OK |
| wknd_product_units_change.json | product=Cold Brew wknd_units_by_product_dec | 53 | 53 | OK |
| wknd_product_units_change.json | product=Cold Brew change | -118 | -118 | OK |
| wknd_product_units_change.json | product=Blueberry Muffin wknd_units_by_product_nov | 131 | 131 | OK |
| wknd_product_units_change.json | product=Blueberry Muffin wknd_units_by_product_dec | 72 | 72 | OK |
| wknd_product_units_change.json | product=Blueberry Muffin change | -59 | -59 | OK |
| wknd_product_units_change.json | product=Cappuccino wknd_units_by_product_nov | 207 | 207 | OK |
| wknd_product_units_change.json | product=Cappuccino wknd_units_by_product_dec | 151 | 151 | OK |
| wknd_product_units_change.json | product=Cappuccino change | -56 | -56 | OK |
| wknd_product_units_change.json | product=Croissant wknd_units_by_product_nov | 168 | 168 | OK |
| wknd_product_units_change.json | product=Croissant wknd_units_by_product_dec | 115 | 115 | OK |
| wknd_product_units_change.json | product=Croissant change | -53 | -53 | OK |
| wknd_product_units_change.json | product=Hot Chocolate wknd_units_by_product_nov | 74 | 74 | OK |
| wknd_product_units_change.json | product=Hot Chocolate wknd_units_by_product_dec | 88 | 88 | OK |
| wknd_product_units_change.json | product=Hot Chocolate change | 14 | 14 | OK |
| wknd_rev_by_channel_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_channel_dec.json | rows matched | 130 | 130 | OK |
| wknd_rev_by_channel_dec.json | groups | 3 | 3 | OK |
| wknd_rev_by_channel_dec.json | channel=delivery revenue | 599.5 | 599.5 | OK |
| wknd_rev_by_channel_dec.json | channel=in-store revenue | 1620.5 | 1620.5 | OK |
| wknd_rev_by_channel_dec.json | channel=takeaway revenue | 1309.75 | 1309.75 | OK |
| wknd_rev_by_channel_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wknd_rev_by_channel_jan.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_channel_jan.json | rows matched | 163 | 163 | OK |
| wknd_rev_by_channel_jan.json | groups | 3 | 3 | OK |
| wknd_rev_by_channel_jan.json | channel=delivery revenue | 1497.5 | 1497.5 | OK |
| wknd_rev_by_channel_jan.json | channel=in-store revenue | 2395 | 2395 | OK |
| wknd_rev_by_channel_jan.json | channel=takeaway revenue | 1426.75 | 1426.75 | OK |
| wknd_rev_by_channel_jan.json | note: rows with no revenue | 1 | 1 | OK |
| wknd_rev_by_channel_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_channel_nov.json | rows matched | 145 | 145 | OK |
| wknd_rev_by_channel_nov.json | groups | 3 | 3 | OK |
| wknd_rev_by_channel_nov.json | channel=delivery revenue | 1962.75 | 1962.75 | OK |
| wknd_rev_by_channel_nov.json | channel=in-store revenue | 2520.75 | 2520.75 | OK |
| wknd_rev_by_channel_nov.json | channel=takeaway revenue | 1349.25 | 1349.25 | OK |
| wknd_rev_by_channel_nov.json | note: rows with no revenue | 2 | 2 | OK |
| wknd_rev_by_date_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_date_dec.json | rows matched | 130 | 130 | OK |
| wknd_rev_by_date_dec.json | groups | 8 | 8 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-05 revenue | 392.25 | 392.25 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-06 revenue | 404 | 404 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-12 revenue | 413.25 | 413.25 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-13 revenue | 504 | 504 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-19 revenue | 403.25 | 403.25 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-20 revenue | 471 | 471 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-26 revenue | 487.75 | 487.75 | OK |
| wknd_rev_by_date_dec.json | date=2026-12-27 revenue | 454.25 | 454.25 | OK |
| wknd_rev_by_date_dec.json | rows sorted by date asc | in order | in order | OK |
| wknd_rev_by_date_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wknd_rev_by_date_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_date_nov.json | rows matched | 145 | 145 | OK |
| wknd_rev_by_date_nov.json | groups | 9 | 9 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-01 revenue | 777.5 | 777.5 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-07 revenue | 525 | 525 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-08 revenue | 711.5 | 711.5 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-14 revenue | 535.5 | 535.5 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-15 revenue | 647.25 | 647.25 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-21 revenue | 798.5 | 798.5 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-22 revenue | 605.5 | 605.5 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-28 revenue | 676.75 | 676.75 | OK |
| wknd_rev_by_date_nov.json | date=2026-11-29 revenue | 555.25 | 555.25 | OK |
| wknd_rev_by_date_nov.json | rows sorted by date asc | in order | in order | OK |
| wknd_rev_by_date_nov.json | note: rows with no revenue | 2 | 2 | OK |
| wknd_rev_by_product_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_product_dec.json | rows matched | 130 | 130 | OK |
| wknd_rev_by_product_dec.json | groups | 7 | 7 | OK |
| wknd_rev_by_product_dec.json | product=Blueberry Muffin revenue | 234.5 | 234.5 | OK |
| wknd_rev_by_product_dec.json | product=Cappuccino revenue | 690 | 690 | OK |
| wknd_rev_by_product_dec.json | product=Cold Brew revenue | 216 | 216 | OK |
| wknd_rev_by_product_dec.json | product=Croissant revenue | 392.5 | 392.5 | OK |
| wknd_rev_by_product_dec.json | product=Drip Coffee revenue | 408.5 | 408.5 | OK |
| wknd_rev_by_product_dec.json | product=Hot Chocolate revenue | 357.5 | 357.5 | OK |
| wknd_rev_by_product_dec.json | product=Latte revenue | 1230.75 | 1230.75 | OK |
| wknd_rev_by_product_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wknd_rev_by_product_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_product_nov.json | rows matched | 145 | 145 | OK |
| wknd_rev_by_product_nov.json | groups | 7 | 7 | OK |
| wknd_rev_by_product_nov.json | product=Blueberry Muffin revenue | 413.5 | 413.5 | OK |
| wknd_rev_by_product_nov.json | product=Cappuccino revenue | 969.5 | 969.5 | OK |
| wknd_rev_by_product_nov.json | product=Cold Brew revenue | 749.75 | 749.75 | OK |
| wknd_rev_by_product_nov.json | product=Croissant revenue | 616.5 | 616.5 | OK |
| wknd_rev_by_product_nov.json | product=Drip Coffee revenue | 940.5 | 940.5 | OK |
| wknd_rev_by_product_nov.json | product=Hot Chocolate revenue | 310.5 | 310.5 | OK |
| wknd_rev_by_product_nov.json | product=Latte revenue | 1832.5 | 1832.5 | OK |
| wknd_rev_by_product_nov.json | note: rows with no revenue | 2 | 2 | OK |
| wknd_rev_by_weekday_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_weekday_dec.json | rows matched | 130 | 130 | OK |
| wknd_rev_by_weekday_dec.json | groups | 2 | 2 | OK |
| wknd_rev_by_weekday_dec.json | weekday=Saturday revenue | 1696.5 | 1696.5 | OK |
| wknd_rev_by_weekday_dec.json | weekday=Sunday revenue | 1833.25 | 1833.25 | OK |
| wknd_rev_by_weekday_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wknd_rev_by_weekday_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_by_weekday_nov.json | rows matched | 145 | 145 | OK |
| wknd_rev_by_weekday_nov.json | groups | 2 | 2 | OK |
| wknd_rev_by_weekday_nov.json | weekday=Saturday revenue | 2535.75 | 2535.75 | OK |
| wknd_rev_by_weekday_nov.json | weekday=Sunday revenue | 3297 | 3297 | OK |
| wknd_rev_by_weekday_nov.json | note: rows with no revenue | 2 | 2 | OK |
| wknd_rev_change.json | earlier | 5832.75 | 5832.75 | OK |
| wknd_rev_change.json | later | 3529.75 | 3529.75 | OK |
| wknd_rev_change.json | change | -2303 | -2303 | OK |
| wknd_rev_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_dec.json | rows matched | 130 | 130 | OK |
| wknd_rev_dec.json | value | 3529.75 | 3529.75 | OK |
| wknd_rev_dec.json | note: rows with no revenue | 3 | 3 | OK |
| wknd_rev_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_rev_nov.json | rows matched | 145 | 145 | OK |
| wknd_rev_nov.json | value | 5832.75 | 5832.75 | OK |
| wknd_rev_nov.json | note: rows with no revenue | 2 | 2 | OK |
| wknd_units_by_product_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_units_by_product_dec.json | rows matched | 130 | 130 | OK |
| wknd_units_by_product_dec.json | groups | 7 | 7 | OK |
| wknd_units_by_product_dec.json | product=Blueberry Muffin units | 72 | 72 | OK |
| wknd_units_by_product_dec.json | product=Cappuccino units | 151 | 151 | OK |
| wknd_units_by_product_dec.json | product=Cold Brew units | 53 | 53 | OK |
| wknd_units_by_product_dec.json | product=Croissant units | 115 | 115 | OK |
| wknd_units_by_product_dec.json | product=Drip Coffee units | 133 | 133 | OK |
| wknd_units_by_product_dec.json | product=Hot Chocolate units | 88 | 88 | OK |
| wknd_units_by_product_dec.json | product=Latte units | 255 | 255 | OK |
| wknd_units_by_product_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_units_by_product_nov.json | rows matched | 145 | 145 | OK |
| wknd_units_by_product_nov.json | groups | 7 | 7 | OK |
| wknd_units_by_product_nov.json | product=Blueberry Muffin units | 131 | 131 | OK |
| wknd_units_by_product_nov.json | product=Cappuccino units | 207 | 207 | OK |
| wknd_units_by_product_nov.json | product=Cold Brew units | 171 | 171 | OK |
| wknd_units_by_product_nov.json | product=Croissant units | 168 | 168 | OK |
| wknd_units_by_product_nov.json | product=Drip Coffee units | 302 | 302 | OK |
| wknd_units_by_product_nov.json | product=Hot Chocolate units | 74 | 74 | OK |
| wknd_units_by_product_nov.json | product=Latte units | 374 | 374 | OK |
| wknd_units_change.json | earlier | 1427 | 1427 | OK |
| wknd_units_change.json | later | 867 | 867 | OK |
| wknd_units_change.json | change | -560 | -560 | OK |
| wknd_units_dec.json | rows scanned | 1480 | 1480 | OK |
| wknd_units_dec.json | rows matched | 130 | 130 | OK |
| wknd_units_dec.json | value | 867 | 867 | OK |
| wknd_units_nov.json | rows scanned | 1480 | 1480 | OK |
| wknd_units_nov.json | rows matched | 145 | 145 | OK |
| wknd_units_nov.json | value | 1427 | 1427 | OK |
| wknd_weekday_rev_change.json | weekday=Sunday wknd_rev_by_weekday_nov | 3297 | 3297 | OK |
| wknd_weekday_rev_change.json | weekday=Sunday wknd_rev_by_weekday_dec | 1833.25 | 1833.25 | OK |
| wknd_weekday_rev_change.json | weekday=Sunday change | -1463.75 | -1463.75 | OK |
| wknd_weekday_rev_change.json | weekday=Saturday wknd_rev_by_weekday_nov | 2535.75 | 2535.75 | OK |
| wknd_weekday_rev_change.json | weekday=Saturday wknd_rev_by_weekday_dec | 1696.5 | 1696.5 | OK |
| wknd_weekday_rev_change.json | weekday=Saturday change | -839.25 | -839.25 | OK |
