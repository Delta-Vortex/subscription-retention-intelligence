import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import db  # noqa: E402
import run_pipeline  # noqa: E402
from cases import CASES, MEMBERS  # noqa: E402


@pytest.fixture(scope="session")
def case_folder(tmp_path_factory):
    """Hand-written histories in the source file layout."""
    folder = tmp_path_factory.mktemp("cases")
    header = "msno,payment_method_id,payment_plan_days,plan_list_price,actual_amount_paid,is_auto_renew,transaction_date,membership_expire_date,is_cancel\n"
    rows = [f"{name},{','.join(str(v) for v in row)}\n" for name, case in CASES.items() for row in case]
    (folder / "transactions.csv").write_text(header + "".join(rows))
    (folder / "transactions_v2.csv").write_text(header)
    (folder / "members_v3.csv").write_text("msno,city,bd,gender,registered_via,registration_init_time\n" + "".join(
        f"{name},1,{age},,3,{registered}\n" for name, (age, registered) in MEMBERS.items()))
    for name in ("train.csv", "train_v2.csv"):
        (folder / name).write_text("msno,is_churn\n")
    return folder


@pytest.fixture(scope="session")
def cases(case_folder):
    run_pipeline.build("retention_test", case_folder)
    with db.connect("retention_test") as con:
        yield con


@pytest.fixture(scope="session")
def demo():
    """The synthetic database, created by scripts/run_pipeline.py."""
    with db.connect(db.DATABASES["demo"]) as con:
        yield con
