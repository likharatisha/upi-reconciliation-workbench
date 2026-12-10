# UPI Reconciliation Workbench

A Python and SQLite portfolio project that reconciles orders against synthetic UPI gateway exports. It produces an interactive offline dashboard and a SQL/CSV audit trail. No UPI API, application credentials, or paid services are needed.

## Start here

1. Download or clone this repository and open [sample_dashboard.html](sample_dashboard.html) in Chrome or Edge to explore the pre-generated results. Use the status filter, order search, amount sorting, and **Export filtered CSV**.
2. To run the project, open a terminal inside the cloned project folder. With Python 3.10+ installed, run:

| What | Windows | Mac/Linux |
| --- | --- | --- |
| Run the demo | py reconcile.py | python3 reconcile.py |
| Run tests | py -m unittest discover -v | python3 -m unittest discover -v |
| Generate a larger fixture | py generate_demo.py --orders 5000 --out demo5000 | python3 generate_demo.py --orders 5000 --out demo5000 |
| Process that fixture | py reconcile.py --data demo5000 --out output5000 | python3 reconcile.py --data demo5000 --out output5000 |

On Windows, if **py** is unavailable and **python** works, use **python** instead. You can also double-click **Run_Demo_Windows.bat** once Python is installed. The generated report lives in the chosen output folder.

## How it works

**CSV input → validation and quarantine → SQLite → SQL reconciliation → dashboard and reports.**

- Python validates IDs, dates, positive amounts, and gateway status. Money is stored as integer paise, avoiding float arithmetic.
- Exact duplicate records are logged and counted only once. Conflicting records for one payment reference are quarantined instead of picking a winner.
- A SQL CTE aggregates payment attempts by order. A LEFT JOIN retains orders with missing payments; a separate reverse join finds payments whose orders are absent from the valid order export.
- An order with one successful payment of the expected amount matches even if a prior attempt failed. Two distinct successful references are flagged even if their combined amount happens to equal the total. A pending attempt is kept separate from a failed one.
- An invalid record linked to an otherwise valid order puts the order in **Data Quality Review**. Payments linked to invalid or missing orders can appear as orphan payments; this is not proof of fraud.
- A rerun rebuilds the snapshot rather than appending transactions. Input checksums in **run_manifest.json** let you compare runs. Run one process per output folder.

## Verified results

| Dataset | Valid orders | Matched | Need review | Orphan payments | Rejected input rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bundled small fixture | 14 | 5 | 9 | 1 | 6 |
| Generator, 5,000 orders, seed 42 | 5,000 | 4,576 | 424 | 1 | 55 |

The small fixture is deliberately heavy on edge cases. Neither match rate represents real transaction data. Rejected rows and orphan payments are tracked separately from order counts and should not be added to the number of orders needing review.

## Outputs

- **dashboard.html**: standalone interactive report, with a filterable, paginated exception queue and filtered CSV export.
- **reconciliation.sqlite**: valid orders and payments, rejected rows, and reconciliation snapshot.
- **reconciliation.csv**, **exceptions.csv**: all valid orders and just the non-matching ones, respectively. Money columns end in **_paise**; divide by 100 in Power BI for rupees.
- **orphan_payments.csv**, **rejected_rows.csv**: source data that needs separate investigation.
- **summary.json**, **run_manifest.json**: counts and input SHA-256 hashes.

To explore the SQL in SQLite, query the **reconciliation** table:

    SELECT status, COUNT(*) AS orders
    FROM reconciliation
    GROUP BY status
    ORDER BY orders DESC;

The order difference column is valid successful payment amount minus expected order amount. A negative value on pending, missing, failed, or data-quality rows is not a confirmed loss.

## Scope

Synthetic data only. This is an offline order-to-gateway export comparison, not a live UPI integration or bank settlement system. It does not handle refunds, reversals, partial payments, or out-of-order settlement events. Do not upload real transaction exports to a public repository.

See [INTERVIEW_DEMO.md](INTERVIEW_DEMO.md) for a walkthrough, one change you can make yourself, and a résumé example.
