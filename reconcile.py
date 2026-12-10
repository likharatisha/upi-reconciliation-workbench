"""Offline UPI reconciliation demo. Standard library only."""
import argparse
import csv
import html
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDERS = ("order_id", "order_date", "amount_inr")
PAYMENTS = ("payment_ref", "order_id", "amount_inr", "gateway_status")
REJECT = ("source", "line", "record_id", "order_id", "reason", "raw_data")
ID = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,39}")
MONEY = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,2})?")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

SCHEMA = """
CREATE TABLE orders (
    order_id TEXT PRIMARY KEY, order_date TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0)
);
CREATE TABLE payments (
    payment_ref TEXT PRIMARY KEY, order_id TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    gateway_status TEXT NOT NULL CHECK (gateway_status IN ('SUCCESS','FAILED','PENDING'))
);
CREATE INDEX payments_by_order ON payments(order_id);
CREATE TABLE rejected (
    source TEXT NOT NULL, line INTEGER NOT NULL, record_id TEXT,
    order_id TEXT, reason TEXT NOT NULL, raw_data TEXT NOT NULL
);
"""

def paise(text):
    if not MONEY.fullmatch(text):
        raise ValueError("INVALID_AMOUNT")
    whole, _, fractional = text.partition(".")
    value = int(whole) * 100 + int(fractional.ljust(2, "0"))
    if value <= 0:
        raise ValueError("INVALID_AMOUNT")
    return value

def load_rows(path, source, fields):
    """Validate rows and quarantine every row for conflicting keys."""
    candidates, rejected = defaultdict(list), []
    bad_keys = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or not set(fields).issubset(header):
            raise ValueError(f"{path.name}: required columns: {', '.join(fields)}")
        for original in reader:
            line = reader.line_num
            row = {k: (original.get(k) or "").strip() for k in fields}
            key = row[fields[0]].upper()
            order_id = row["order_id"].upper()
            raw = json.dumps(row, ensure_ascii=False, sort_keys=True)
            try:
                if None in original or any(original.get(k) is None for k in fields):
                    raise ValueError("INVALID_COLUMNS")
                if not ID.fullmatch(key) or not ID.fullmatch(order_id):
                    raise ValueError("INVALID_IDENTIFIER")
                amount = paise(row["amount_inr"])
                if source == "orders":
                    try:
                        if not ISO_DATE.fullmatch(row["order_date"]):
                            raise ValueError
                        order_date = date.fromisoformat(row["order_date"]).isoformat()
                    except ValueError:
                        raise ValueError("INVALID_DATE") from None
                    record = (key, order_date, amount)
                else:
                    status = row["gateway_status"].upper()
                    if status not in {"SUCCESS", "FAILED", "PENDING"}:
                        raise ValueError("INVALID_STATUS")
                    record = (key, order_id, amount, status)
                candidates[key].append((record, line, order_id, raw))
            except ValueError as error:
                if ID.fullmatch(key):
                    bad_keys.add(key)
                rejected.append((source, line, key, order_id, str(error), raw))
    accepted = []
    for key, group in candidates.items():
        conflict = key in bad_keys or any(r[0] != group[0][0] for r in group)
        for i, (record, line, order_id, raw) in enumerate(group):
            if conflict or i:
                reason = "CONFLICTING_KEY" if conflict else "EXACT_DUPLICATE"
                rejected.append((source, line, key, order_id, reason, raw))
            else:
                accepted.append(record)
    return accepted, rejected

def rows(db, script):
    return [dict(row) for row in db.execute((ROOT / script).read_text(encoding="utf-8"))]

def write_csv(path, fields, records):
    with path.open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

def inr(p):
    sign = "-" if p < 0 else ""
    return f"{sign}{abs(p)//100:,}.{abs(p)%100:02d}"

def dashboard(summary, results):
    def escape(x):
        return html.escape(str(x))
    cards = [
        ("Valid orders", summary["valid_orders"]),
        ("Matched", summary["matched_orders"]),
        ("Needs review", summary["orders_needing_review"]),
        ("Orphan payments", summary["orphan_payment_rows"]),
        ("Quarantined rows", summary["rejected_input_rows"]),
    ]
    card_html = "".join(f"<div class='card'><strong>{n}</strong>{label}</div>" for label, n in cards)
    status_html = "".join(f"<tr><td><span class='meter' style='--pct:{100*n/max(1,summary['valid_orders']):.1f}%'></span>{escape(s.replace('_', ' ').title())}</td><td>{n}</td></tr>"
                          for s, n in summary["order_status_counts"].items())
    report = "".join(
        f"<tr data-status='{r['status']}' data-delta='{r['difference_paise']}'><td>{escape(r['order_id'])}</td><td>{escape(r['status'].replace('_', ' ').title())}</td>"
        f"<td>{inr(r['expected_paise'])}</td><td>{inr(r['paid_paise'])}</td>"
        f"<td>{inr(r['difference_paise'])}</td></tr>" for r in results
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>UPI Reconciliation | Review Dashboard</title>
<style>
body{{margin:0;background:#f1f5f9;color:#172c3e;font:16px system-ui,sans-serif}}
main{{max-width:1080px;margin:auto;padding:36px 18px}}h1{{font-size:clamp(1.8rem,6vw,3rem);margin:10px 0}}
.hero{{background:#12364a;border-radius:22px;color:#fff;padding:clamp(20px,5vw,38px)}}
.tag{{color:#8ee8d1;letter-spacing:.1em;font-size:.83rem;font-weight:700}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:19px 0}}
.card,section{{background:white;border:1px solid #d9e4ea;border-radius:14px;padding:16px}}
.card strong{{display:block;color:#096554;font-size:1.9rem}}section{{margin:16px 0}}h2{{margin-top:0}}
.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;text-align:left}}
td,th{{padding:10px 8px;border-bottom:1px solid #e2e8f0}}th{{background:#e9f5f2}}
form{{display:flex;gap:9px;align-items:end;flex-wrap:wrap;margin-bottom:12px}}
label{{display:flex;flex-direction:column;gap:4px;font-size:.85rem;font-weight:600}}
input,select,button{{padding:8px;border:1px solid #a9b9c6;border-radius:7px;background:white;color:inherit;font:inherit}}
button{{cursor:pointer}}.primary{{background:#096554;color:white;border-color:#096554}}
.meter{{display:inline-block;width:70px;height:.55rem;border-radius:9px;margin-right:8px;background:linear-gradient(to right,#11876c 0 var(--pct),#e1ede9 var(--pct) 100%)}}
tr[hidden]{{display:none}} .nav{{display:flex;align-items:center;gap:10px;margin-top:12px}}
small{{display:block;color:#435467;margin-top:14px}}
</style></head><body><main>
<header class="hero"><div class="tag">PORTFOLIO DEMO</div><h1>UPI Reconciliation</h1>
<p>Compare order totals against gateway payment records and see what needs a closer look.</p></header>
<div class="grid">{card_html}</div>
<section><h2>Order status</h2><table><thead><tr><th>Status</th><th>Orders</th></tr></thead>
<tbody>{status_html}</tbody></table></section>
<section><h2>Exception queue</h2>
<form id="filters">
<label>Order search<input id="query" type="search" placeholder="e.g. ORD-003"></label>
<label>Status<select id="status"><option value="review">Needs review</option><option value="all">All orders</option>
{''.join(f'<option value="{status}">{escape(status.replace("_", " ").title())}</option>' for status in summary["order_status_counts"])}</select></label>
<label>Sort by<select id="sort"><option value="id">Order ID</option><option value="delta">Largest absolute difference</option></select></label>
<button id="export" class="primary" type="button">Export filtered CSV</button>
</form><div class="scroll"><table><thead><tr>
<th>Order</th><th>Reason</th><th>Expected (₹)</th><th>Valid successful payments (₹)</th><th>Difference (₹)</th>
</tr></thead><tbody id="results">{report}<tr id="empty" hidden><td colspan="5">No matching orders.</td></tr></tbody></table></div>
<div class="nav"><button id="prev" type="button">Previous</button><span id="row-count" role="status"></span><button id="next" type="button">Next</button></div>
<small>Difference = valid successful payments minus expected amount. Negative amounts on pending, failed,
missing, or data-quality rows are review signals, not confirmed losses. Orphan payments are reported separately.</small></section>
</main><script>{(ROOT / "dashboard.js").read_text(encoding="utf-8")}</script></body></html>"""

def run(data_dir, output):
    orders, order_rejects = load_rows(data_dir / "orders.csv", "orders", ORDERS)
    payments, payment_rejects = load_rows(data_dir / "payments.csv", "payments", PAYMENTS)
    rejected = sorted(order_rejects + payment_rejects, key=lambda x: (x[0], x[1]))
    output.mkdir(parents=True, exist_ok=True)
    # Build a new snapshot without writing over the last snapshot until SQL succeeds.
    stage = output / ".reconciliation.tmp.sqlite"
    stage.unlink(missing_ok=True)
    try:
        db = sqlite3.connect(stage)
        try:
            db.row_factory = sqlite3.Row
            with db:
                db.executescript(SCHEMA)
                db.executemany("INSERT INTO orders VALUES (?, ?, ?)", orders)
                db.executemany("INSERT INTO payments VALUES (?, ?, ?, ?)", payments)
                db.executemany("INSERT INTO rejected VALUES (?, ?, ?, ?, ?, ?)", rejected)
                result = rows(db, "reconcile.sql")
                orphan = rows(db, "orphans.sql")
                db.execute("CREATE TABLE reconciliation AS " + (ROOT / "reconcile.sql").read_text(encoding="utf-8"))
        finally:
            db.close()
        stage.replace(output / "reconciliation.sqlite")
    finally:
        stage.unlink(missing_ok=True)
    order_fields = ("order_id","order_date","expected_paise","paid_paise","difference_paise",
                    "payment_attempts","successful_attempts","status")
    exceptions = [r for r in result if r["status"] != "MATCHED"]
    counts = Counter(r["status"] for r in result)
    summary = {
        "valid_orders": len(orders), "valid_payment_rows": len(payments),
        "matched_orders": counts["MATCHED"], "orders_needing_review": len(exceptions),
        "orphan_payment_rows": len(orphan), "rejected_input_rows": len(rejected),
        "match_rate_pct": round(100 * counts["MATCHED"] / len(orders), 2) if orders else None,
        "order_status_counts": dict(sorted(counts.items())),
    }
    manifest = {
        "mode": "full_snapshot",
        "inputs": {
            name: hashlib.sha256((data_dir / name).read_bytes()).hexdigest()
            for name in ("orders.csv", "payments.csv")
        },
        "input_order_rows": len(orders) + len(order_rejects),
        "input_payment_rows": len(payments) + len(payment_rejects),
    }
    (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    write_csv(output / "reconciliation.csv", order_fields, result)
    write_csv(output / "exceptions.csv", order_fields, exceptions)
    write_csv(output / "orphan_payments.csv", ("payment_ref","order_id","amount_paise","gateway_status"), orphan)
    write_csv(output / "rejected_rows.csv", REJECT, [dict(zip(REJECT, r)) for r in rejected])
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (output / "dashboard.html").write_text(dashboard(summary, result), encoding="utf-8")
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT, help="Folder containing orders.csv and payments.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "output", help="Folder for reports and SQLite snapshot")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.data, args.out), indent=2))
    except (OSError, ValueError, csv.Error, sqlite3.Error) as error:
        parser.exit(1, f"Reconciliation failed: {error}\n")

if __name__ == "__main__":
    main()
