"""Run the whole project in order: data, pipeline, statistics, findings and independent validation."""
import argparse
import subprocess
import sys

import db


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    parser.add_argument("--reporting-only", action="store_true", help="keep the loaded data and history, rebuild the rest")
    args = parser.parse_args()
    profile = args.profile
    real = profile == "real"
    steps = [] if real or args.reporting_only else [["make_demo_data.py"]]
    steps += [[name, "--profile", profile] for name in ("run_pipeline.py", "retention_statistics.py", "findings.py", "check_labels.py", "validate.py")]
    if args.reporting_only:
        steps[0].append("--reporting-only")
    if real:
        steps[-1] += ["--share", "5"]      # the whole file does not fit in memory in plain Python
    for step in steps:
        print(f"\n== {' '.join(step)}", flush=True)
        if subprocess.run([sys.executable, str(db.ROOT / "scripts" / step[0]), *step[1:]]).returncode:
            sys.exit(f"{step[0]} stopped with an error")
    print("\nALL STEPS FINISHED")


if __name__ == "__main__":
    main()
