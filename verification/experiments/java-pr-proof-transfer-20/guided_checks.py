"""Independent value checks for the named finite histories on the original deployments."""
def fields(call):
    return dict(line.split("=",1) for line in call["stdout"].splitlines() if "=" in line and not line.startswith("["))


def check(n, data):
    if not data or any(s.get("stage")!="measured" for s in data["sides"].values()):
        return {"expected":False,"reason":"both original observations are required"}
    vals={side:[fields(c) for c in r["calls"]] for side,r in data["sides"].items()}
    old,new=vals["parent"],vals["fix"]
    op,fix=old[0],new[0]
    if n==13:
        inputs=(-2147483648,-2147483647,-2147483632,-2147483631,-17,-1,0)
        ok=all(fix.get(str(i))=="abcdefg..." and op.get(str(i))==("...jklmnop" if i<=-2147483632 else "abcdefg...") for i in inputs)
        ok=ok and op.get("short")==fix.get("short")=="abc"
    elif n==14:
        ok=all(fix.get(k+"-rejected")=="IndexOutOfBoundsException|first,second|first" and
               op.get(k+"-rejected")=="IndexOutOfBoundsException|first,second|ConcurrentModificationException" and
               op.get(k+"-valid")==fix.get(k+"-valid") and fix.get(k+"-valid","").endswith("|ConcurrentModificationException")
               for k in ("add","remove"))
    elif n==15:
        ok=(op.get("concat")=="absent" and fix.get("concat")=="present" and fix.get("mismatches")=="0"
            and fix.get("histories")=="240" and op.get("legacy")==fix.get("legacy")=="[1, 2]")
    elif n==16:
        ok=all(x.get("expanded")=="true" and x.get("contents")=="[1, 2, 3, 31, 32, 33]" and
               x.get("boundsChecks")=="true" and x.get("source")=="[31, 32, 33]" for x in (op,fix))
    elif n==17:
        provider="org.apache.maven.internal.xml.DefaultXmlService"
        ok=len(old)==len(new)==3
        if ok:
            ok=(new[0].get("provider")==new[0].get("api-resource")==provider and new[0].get("loader")=="api" and new[0].get("element")=="configuration"
                and old[0].get("first-failure")=="XmlService.read" and old[0].get("api-resource")==provider
                and all(xs[1].get("loader")=="context" and xs[1].get("provider")==xs[1].get("context-resource")==provider and
                        xs[1].get("element")=="configuration" and xs[2].get("first-failure")=="XmlService.read" and
                        xs[2].get("api-resource")==xs[2].get("context-resource")=="absent" for xs in (old,new))
                and all(len(s["receiptTransfer"])==9 and all(v["accepted"]==(v["from"]==v["to"]) for v in s["receiptTransfer"])
                        for s in data["sides"].values()))
    elif n==18:
        ok=all(all(x.get(k)==v for k,v in {"active0":"1,0","disposed0":"1,1","active1":"2,1","disposed1":"2,2"}.items()) for x in (op,fix))
        # A finite oracle calibration for the requested two-actor *outcome set*. It carries no schedule or Java execution claim.
        allowed={(0,0),(1,1)}
        return {"expected":ok,"syntheticOutcomeOracle":[{"counts":[a,b],"allowed":(a,b) in allowed,"exactlyOne":(a,b)==(1,1)}
                for a,b in ((0,0),(1,1),(1,0),(0,1))],"scope":"ordinary complete subscriptions plus a separately checked synthetic terminal-count oracle"}
    elif n==19:
        ok=len(old)==len(new)==2 and all(x[1].get("value")=="second" and x[1].get("keep")=="sentinel" for x in (old,new))
    elif n==20:
        ok=(all(x.get("legacy")=="480" and x.get("aliases")=="15" and x.get("mismatches")=="0" for x in (op,fix))
            and op.get("ranged")=="false" and op.get("slices")=="0" and fix.get("ranged")=="true" and fix.get("slices")=="5376")
    else: raise ValueError("unknown guided position")
    return {"expected":bool(ok),"reason":"side-specific values and independent controls match" if ok else "registered readback was missing or disagreed"}
