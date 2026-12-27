"""Run the whole pipeline and check the key results. Usage: python run_all.py"""
import subprocess, sys
import pandas as pd

for script in ["clean", "metrics", "questions", "experiment", "scenario", "habit"]:
    print(f"\n===== {script}.py =====", flush=True)
    subprocess.run([sys.executable, f"src/{script}.py"], check=True)

a = pd.read_csv("data/processed/answers.csv").set_index("no")["answer"].astype(str)
expected = {1: "316981", 3: "16.89", 6: "-21.52", 7: "Hyderabad", 8: "85.72",
            10: "3702", 11: "102224", 12: "14.85"}
wrong = [n for n, text in expected.items() if text not in a[n]]
assert len(a) == 12 and not wrong, f"Check questions: {wrong}"
print("\nALL CHECKS PASSED")
