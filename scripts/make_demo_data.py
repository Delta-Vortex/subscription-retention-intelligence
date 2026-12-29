"""Create synthetic subscription data in the KKBox file layout.

Every price, plan, probability and customer here is invented. Nothing is measured from, or tuned to, the KKBox data.
The files let anyone run the project, and are the only source of the figures and screenshots published with it.
"""
import argparse
import base64
import csv
import datetime as dt
import random

import db

START, CUTOFF = dt.date(2015, 1, 1), dt.date(2017, 3, 31)
DAY = dt.timedelta(days=1)
# plan days: (list price, renewal probability in the first months)
PLANS = {30: (120, 0.80), 90: (340, 0.72), 180: (650, 0.66), 365: (1200, 0.60)}
METHODS = {1: ("card", 0.03), 2: ("card", 0.02), 3: ("wallet", 0.0), 4: ("carrier", -0.02),
           5: ("transfer", -0.07), 6: ("voucher", -0.16)}
CHANNELS = {1: 0.02, 2: 0.0, 3: -0.05, 4: -0.02}
HEADER = ["msno", "payment_method_id", "payment_plan_days", "plan_list_price", "actual_amount_paid",
          "is_auto_renew", "transaction_date", "membership_expire_date", "is_cancel"]


def number(day: dt.date) -> int:
    return day.year * 10000 + day.month * 100 + day.day


class Customer:
    def __init__(self, rng: random.Random):
        self.rng, self.rows = rng, []
        self.id = base64.b64encode(rng.randbytes(32)).decode()
        self.channel = rng.choices(list(CHANNELS), [30, 25, 25, 20])[0]
        self.age = rng.choices([0, rng.randint(15, 65), rng.choice([-40, 150, 1030])], [45, 53, 2])[0]
        self.existing = rng.random() < 0.30
        if self.existing:
            self.first = START + rng.randint(0, 29) * DAY
            self.registered = START - rng.randint(60, 2500) * DAY
        else:
            # sign-ups grow slowly over the period
            self.first = START + int((CUTOFF - START).days * rng.random() ** 0.8) * DAY
            wait = rng.randint(0, 5) if rng.random() < 0.8 else rng.randint(40, 700)
            self.registered = self.first - wait * DAY
        self.has_member_record = rng.random() < 0.9

    def buy(self, day, expiry, plan, price, paid):
        self.rows.append([self.id, self.method, plan, price, paid, int(self.auto), number(day), number(expiry), 0])

    def cancel(self, day, expiry, plan, price):
        self.rows.append([self.id, self.method, plan, price, price, int(self.auto), number(day), number(expiry), 1])

    def choose(self):
        r = self.rng
        self.method = r.choices(list(METHODS), [28, 20, 18, 14, 12, 8])[0]
        # automatic renewal is offered for cards, wallets and carrier billing, so the two factors are related
        self.auto = METHODS[self.method][0] in ("card", "wallet", "carrier") and r.random() < 0.78
        self.plan = 30 if self.auto else r.choices(list(PLANS), [62, 20, 10, 8])[0]

    def stay(self, tenure: int, trial: bool) -> float:
        p = 0.52 if trial else PLANS[self.plan][1]
        p += METHODS[self.method][1] + CHANNELS[self.channel] + (0.11 if self.auto else 0)
        p += min(tenure / 30 * 0.012, 0.10) + (0.05 if self.existing else 0)
        return min(max(p, 0.05), 0.975)

    def live(self):
        r, day, expiry, spell_start = self.rng, self.first, None, self.first
        self.choose()
        trial = not self.existing and r.random() < 0.25
        while day <= CUTOFF:
            plan, price = (7, 0) if trial else (self.plan, PLANS[self.plan][0])
            base = max(day, expiry) if expiry else day
            expiry = base + plan * DAY
            self.buy(day, expiry, plan, price, price)
            stays = r.random() < self.stay((expiry - spell_start).days, trial)
            if r.random() < (0.02 if stays else 0.35):           # an active cancellation
                stop = day + r.randint(1, max((expiry - day).days - 1, 1)) * DAY
                if stop > CUTOFF:
                    return
                expiry = stop if r.random() < 0.5 else expiry
                self.cancel(stop, expiry, plan, price)
                if stays:                                        # a plan change, not a departure
                    self.plan = r.choice([p for p in PLANS if p != self.plan])
                    self.auto = self.auto and self.plan == 30
                    trial, day = False, expiry + r.randint(0, 20) * DAY
                    continue
            trial = False
            if stays:
                late = 0 if self.auto else r.choice([-6, -3, -1, 0, 0, 1, 4, 12, 28])
                day = max(expiry + late * DAY, day + DAY)
            else:
                if r.random() > 0.30:
                    return
                day = expiry + r.randint(31, 330) * DAY          # comes back after confirmed churn
                spell_start = day
                self.choose()

    def damage(self):
        """Add the kinds of defect that the pipeline has to handle."""
        r = self.rng
        for row in list(self.rows):
            x = r.random()
            if x < 0.004:
                self.rows.append(row.copy())                     # repeated row
            elif x < 0.006 and not row[8]:
                self.rows.append([*row[:7], 19700101, 0])        # impossible expiry
            elif x < 0.008 and not row[8]:
                day = dt.datetime.strptime(str(row[6]), "%Y%m%d").date()
                self.rows.append([*row[:7], number(day - 20 * DAY), 0])  # ends before it starts
            elif x < 0.012 and not row[8]:
                row[2] = 0                                       # plan length missing


def labels(customers, year, month):
    """Churn labels written separately from the SQL, straight from the simulated purchases before defects."""
    out = []
    for c in customers:
        expiry, label = None, None
        for row in c.clean_rows:
            day, end = (dt.datetime.strptime(str(v), "%Y%m%d").date() for v in row[6:8])
            due = expiry and (expiry.year, expiry.month) == (year, month)
            if row[8]:
                if expiry and day > expiry:
                    continue
            elif due:
                label = int((day - expiry).days > 30)
            expiry = end
        if expiry and (expiry.year, expiry.month) == (year, month):
            label = 1
        if label is not None:
            out.append([c.id, label])
    return out


def write(name, header, rows):
    with open(db.DATA["demo"] / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows):,} rows")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=60000)
    parser.add_argument("--seed", type=int, default=4)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    db.DATA["demo"].mkdir(parents=True, exist_ok=True)
    customers = [Customer(rng) for _ in range(args.customers)]
    for c in customers:
        c.live()
        c.clean_rows = [r.copy() for r in c.rows]
        c.damage()
    rows = [r for c in customers for r in c.rows]
    rng.shuffle(rows)
    write("transactions.csv", HEADER, [r for r in rows if r[6] <= 20170228])
    write("transactions_v2.csv", HEADER, [r for r in rows if r[6] > 20170228])
    write("members_v3.csv", ["msno", "city", "bd", "gender", "registered_via", "registration_init_time"],
          [[c.id, 1, c.age, "", c.channel, number(c.registered)] for c in customers if c.has_member_record])
    write("train.csv", ["msno", "is_churn"], labels(customers, 2017, 2))
    write("train_v2.csv", ["msno", "is_churn"], [])


if __name__ == "__main__":
    main()
