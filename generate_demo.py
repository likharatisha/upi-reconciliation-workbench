"""Generate reproducible synthetic data. Does not overwrite sample files."""
import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(header)
        out.writerows(rows)

def money(amount):
    return f"{amount//100}.{amount%100:02d}"

def generate(out, n, seed):
    r = random.Random(seed)
    orders, payments = [], []
    for i in range(1, n+1):
        oid = f"DEMO-{i:06d}"
        ref = f"SIM-{i:06d}"
        days = timedelta(days=r.randrange(30))
        amount = r.randint(5000, 2000000)
        total = money(amount)
        orders.append((oid, (date(2026, 4, 1)+days).isoformat(), total))
        roll = r.randrange(100)
        if roll < 2:
            continue
        if roll < 4:
            payments.append((ref, oid, total, "PENDING"))
        elif roll < 6:
            payments.append((ref, oid, total, "FAILED"))
        elif roll < 8:
            payments.append((ref, oid, money(amount + r.randint(1, 3000)), "SUCCESS"))
        elif roll < 9:
            payments.extend([(ref+"A", oid, total, "SUCCESS"), (ref+"B", oid, total, "SUCCESS")])
        elif roll < 10:
            record = (ref, oid, total, "SUCCESS")
            payments.extend([record, record])
        elif roll < 11:
            payments.extend([(ref+"A", oid, total, "FAILED"), (ref+"B", oid, total, "SUCCESS")])
        else:
            payments.append((ref, oid, total, "SUCCESS"))
    payments.append(("SIM-ORPHAN", "DEMO-UNKNOWN", "341.00", "SUCCESS"))
    r.shuffle(payments)
    out.mkdir(parents=True, exist_ok=True)
    for filename in ("orders.csv", "payments.csv"):
        if (out / filename).exists():
            raise FileExistsError(f"{out / filename} already exists; choose a new folder")
    write_csv(out / "orders.csv", ("order_id", "order_date", "amount_inr"), orders)
    write_csv(out / "payments.csv", ("payment_ref", "order_id", "amount_inr", "gateway_status"), payments)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--orders", type=int, default=5000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", type=Path, default=Path("generated_data"))
    a = p.parse_args()
    if not 1 <= a.orders <= 50000:
        p.error("--orders must be between 1 and 50000")
    try:
        generate(a.out, a.orders, a.seed)
    except OSError as e:
        p.exit(1, f"{e}\n")
    print(f"Wrote {a.orders:,} synthetic orders and payment attempts to {a.out}")
