"""What would switching to a status reading after a replay request do to recorded advice?"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
import pool_status
from itl_inference import Ledger



def compare():
    parent = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    h = Ledger()
    for row in parent.rows():
        f = row["facts"]
        if row["kind"]!="reading" or f["arm"]=="repeat":
            continue
        # Keep the first slot when there is no recorded replay request.
        first = f["arm"]=="selected"
        h.add(row["id"],"reading",parent.revision,mode="derived",
              facts=dict(f,original=first,conditional=first!=(f.get("route")=="replay")),
              gaps=row["gaps"])
    w = h.watch_patterns(kind="reading",by=["lookup"],arm="arm",arms=["selected","status"],measure="parent")
    r = w.selected_match("original","conditional",bounds="refuted")
    print("Commons Pool · original vs status after a recorded replay request")
    print(r["cases"],r["matches"],r["low"],r["high"])
    for c in r["cells"]:
        print(c)
    return r


if __name__=="__main__":
    compare()
