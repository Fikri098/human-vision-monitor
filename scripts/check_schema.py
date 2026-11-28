import sqlite3
con = sqlite3.connect("hvm.db")
for name in ["sessions", "users", "detection_results"]:
    print("===", name, "===")
    for row in con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (name,)):
        print(row[0])
    print()