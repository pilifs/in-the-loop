"""An independent read of worker requests. The original dispatcher never used this parser."""
from collections import Counter
from review import load
from itl_inference import require


def report(h, data):
    events = data["events"]
    counts, transitions, recorded, alternate = Counter(),Counter(),Counter(),Counter()
    missing, uncertain = [],[]
    for i,c in enumerate(data["cases"]):
        decision = h[f"appeal-{i}"]["facts"]
        pick = events[c["chosen"]]["check"]["passed"]
        code, leading = decision["code"], decision["leading"]
        require((not pick or code=="FIX") == decision["reopened"] == c["reopened"], "different dispatch")
        counts[code,leading,pick] += 1
        if code=="?" and pick:
            if leading=="FIX":
                missing.append(f"attack5-{i}")
            if leading=="?":
                uncertain.append(c["id"])
        if c["reopened"]:
            check = events[f"revise5-{i}"]["check"]
            transitions[pick,code,check["passed"]] += 1
        # Compare an advisory decision with an independently checked choice.
        if c["selected"]:
            k = f"settle7-{i}"
            e = events[k]
            recorded[e["code"]] += 1
            alternate[e["leading"]] += 1
    print("Strict choice, leading word, blind pick passed")
    for key,value in sorted(counts.items()):
        print(*key,value)
    print("Reopened stories by starting pass, appeal and next pass")
    for key,value in sorted(transitions.items()):
        print(*key,value)
    print("First missing worker turns if leading FIX counts",len(missing),*missing)
    print("Passing texts with unclear requests even then",len(uncertain),*uncertain)
    print("After two finalist debates, strict",dict(recorded),"leading",dict(alternate))
    return missing


if __name__=="__main__":
    report(*load())
