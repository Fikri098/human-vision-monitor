import sys, os

sys.path.insert(0, r"C:\fikri\BLUEPRINT HumanVisionMonitor")
from scripts.retention import run_retention

if __name__ == "__main__":
    result = run_retention(keep_days=30)
    print("Retention result:", result)
