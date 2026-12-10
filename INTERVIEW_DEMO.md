# 60-second interview walkthrough

“I used synthetic UPI gateway exports to show how an order can be paid, underpaid, missing, or charged twice. Python validates the data and stores money as paise. SQLite aggregates payment attempts and joins them back to orders. The dashboard gives an operations team an exception queue instead of making them compare two CSVs by hand.”

## Show three cases

1. **ORD-003**: Search it under Needs review. Expected ₹1,200; successful payment ₹1,100; difference −₹100. Why: the successful amount does not match the order.
2. **ORD-005**: Two *different* successful references total ₹1,160 against a ₹580 order. Compare it with **ORD-008** under All orders: the same payment reference appeared twice, but it was counted once. The key distinction is a duplicate export row versus multiple successful references.
3. **ORD-011**: Same reference, conflicting amounts. Both source records are quarantined and the order is flagged for review rather than silently choosing a value.

If asked why the data shows relatively many errors, say the small demo is designed to cover edge cases. The second test used a repeatable synthetic dataset of 5,000 orders.

## Make one change yourself

Create a folder called **my_demo** and copy **orders.csv** and **payments.csv** into it. In the copied **payments.csv**, add:

    SIM-NEW,ORD-004,750.00,SUCCESS

Run **py reconcile.py --data my_demo --out my_report** (or use **python3** on Mac/Linux). In the new dashboard, ORD-004 should move from Missing Payment to Matched. Explain which SQL join and conditions caused the change. Add a short note about it to your GitHub README. You can extend this by writing a test for this exact change.

## Suggested résumé entry after you run and understand the project

**UPI Transaction Reconciliation | Python, SQL, SQLite**

Developed and tested a Python and SQLite reconciliation pipeline on 5,000 synthetic orders. Used SQL CTEs and joins to flag missing, mismatched, and multiple successful payments, and created a filterable dashboard with CSV export.

If using the supplied code, describe it honestly as an AI-assisted portfolio project and be clear about which changes and tests you completed yourself. Put it under Projects, not Work Experience.
