"""Copy the Power BI project to local/powerbi_real and point the copy to the KKBox database.

The folder local/ is ignored by Git. The public project keeps using synthetic data.
"""
import shutil

import db

SOURCE, TARGET = db.ROOT / "powerbi", db.ROOT / "local" / "powerbi_real"


def main() -> None:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(SOURCE, TARGET, ignore=shutil.ignore_patterns("cache.abf", "localSettings.json"))
    path = TARGET / "SubscriptionRetention.SemanticModel" / "definition" / "expressions.tmdl"
    text = path.read_text(encoding="utf-8")
    old, new = (f'PostgresDatabase = "{db.DATABASES[p]}"' for p in ("demo", "real"))
    if text.count(old) != 1:
        raise SystemExit("The database parameter was not found")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="")
    (TARGET / "SubscriptionRetention.pbip").rename(TARGET / "PRIVATE_KKBox_Retention.pbip")
    print(f"Private copy: {TARGET / 'PRIVATE_KKBox_Retention.pbip'}")


if __name__ == "__main__":
    main()
