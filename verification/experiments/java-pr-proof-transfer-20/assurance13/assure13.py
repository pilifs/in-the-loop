"""Check the #1875 ASCII statement over every nonpositive Java int."""
import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

from class13 import Class, Unchecked, check
from signed13 import ENTRY, MAIN, OWNER, SMIN, SMAX, STRING, Number, Transfer, constant, covered

HERE=Path(__file__).resolve().parent
TEXT="abcdefghijklmnop"
MARKER="..."
WIDTH=10
CORRECT="abcdefg..."
BAD_PARENT="...jklmnop"
DOMAIN=(SMIN,0)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bound(jar,raw,pin):
    names=jar.namelist()
    check(len(names)==len(set(names)),"Duplicate member in archive")
    actual=sha(raw)
    if actual==pin["sha256"]:
        return {"level":"archive","sha256":actual}
    entries=sorted((name,sha(jar.read(name))) for name in names)
    identity={"count":len(entries),"sha256":sha(json.dumps(entries,separators=(",",":")).encode())}
    check(identity==pin["entries"],"Archive and entry inventory both differ from receipt")
    return {"level":"entries","sha256":actual,"entries":identity}


def expected_caller(literal):
    check(literal==TEXT and len(literal)==16 and literal.isascii(),"Literal differs from fixed study statement")
    return [("ldc",literal),("iload",0),("iconst",WIDTH),
            ("invokestatic",(OWNER,"abbreviate",ENTRY)),("areturn",None)]


def verify_caller(path):
    c=Class(path.read_bytes())
    key=("observe","(I)"+STRING)
    check(c.name=="P13SignedCaller" and key in c.methods,"Wrong independent caller")
    m=c.methods[key]
    check(m.flags==9 and not m.handlers,"Caller must have public static observe(int) with no handlers")
    body=[(kind,arg) for kind,arg,_ in m.decoded().values()]
    check(body==expected_caller(TEXT),"Caller literal, width, argument order or target descriptor differs")
    return {"classSha256":c.digest,"methodCodeSha256":sha(m.code),"method":c.name+".observe"+m.desc}


def by_result(parts):
    covered(DOMAIN,[span for span,_,_ in parts])
    merged=[]
    for (lo,hi),val,_ in sorted(parts,key=lambda p:p[0]):
        check(isinstance(val,str),"Returned value is outside the observation")
        if merged and merged[-1]["value"]==val and merged[-1]["to"]+1==lo:
            merged[-1]["to"]=hi
        else:
            merged.append({"from":lo,"to":hi,"value":val})
    for r in merged:
        r["count"]=r["to"]-r["from"]+1
    return merged


def at(table,x):
    return next(r["value"] for r in table if r["from"]<=x<=r["to"])


def expect_partition(rows,expected):
    triples=[(r["from"],r["to"],r["value"]) for r in rows]
    check(triples==expected,"The derived return partition differs from the independent registration")


def verified(side,cls):
    run=Transfer(cls)
    # Input z is an arbitrary bit pattern interpreted as a signed Java int in DOMAIN.
    arguments=[TEXT,Number(1,0),constant(WIDTH)]
    rows=by_result(run.run(("abbreviate",ENTRY),arguments,DOMAIN))
    length=len(TEXT)
    cap=WIDTH-len(MARKER)
    cut=length-SMAX-1
    head=TEXT[:cap]+MARKER
    tail=MARKER+TEXT[length-cap:]
    check((head,tail)==(CORRECT,BAD_PARENT) and length>WIDTH and 0<=cap<length,
          "Independent string observer or cutpoint changed")
    # Domain's mathematical difference is 16..2147483664. Only a single period of signed wrap is possible.
    check(cut==SMIN+16 and length-cut==SMAX+1 and length-(cut+1)==SMAX
          and length-SMIN<2**63 and length>cap and length-SMIN-2**32<=cap
          and 0<=len(MARKER)+1,"Independent signed cutpoint arithmetic failed")
    expected_parent=[(SMIN,cut,tail),(cut+1,0,head)]
    expected_fix=[(SMIN,0,head)]
    expect_partition(rows,expected_fix if side=="fix" else expected_parent)
    # Witness points are readings from the checked transfer. P13SignedCaller replays them separately on the JDK.
    witnesses=[{"offset":x,"returned":at(rows,x),"registeredExpected":head,
                "contradictsPositiveEquality":at(rows,x)!=head}
               for x in (SMIN,SMIN+15,cut,cut+1,-1)]
    post=at(rows,0)
    check(post==head,"Independent post-call control at zero failed")
    # A candidate with the correct shape and length but a wrong character must fail the same output equality.
    other_value="abcdefh..."
    check(len(other_value)==len(head) and at(rows,0)!=other_value,"Wrong output survived an accessible call")
    try:
        expected_caller("abcdefghijklmnoq")
    except Unchecked as e:
        literal_control={"accepted":False,"reason":str(e),
                         "differentLiteral":"abcdefghijklmnoq","originalLiteral":TEXT}
    else:
        raise Unchecked("A different source literal was accepted for this registration")
    controls={"wrongOutput":{"candidate":other_value,"offset":0,"returned":post,"accepted":False},
              "wrongSourceLiteral":literal_control}
    if side=="fix":
        check(len(run.long_subtractions)==1,"Expected unique actual lsub on landed bytecode")
        altered=Transfer(cls,narrow_lsub=True)
        altrows=by_result(altered.run(("abbreviate",ENTRY),arguments,DOMAIN))
        expect_partition(altrows,expected_parent)
        check(at(altrows,SMIN)!=CORRECT,"Narrowed alternative accepted")
        controls["arithmetic"]={"kind":"counterfactual transfer at the landed lsub PC",
            "pc":run.long_subtractions[0],"operation":"signed int subtraction followed by signed widening",
            "returnedPartitions":altrows,"fullDomainHeadClaimAccepted":False}
    else:
        check(not run.long_subtractions,"Unexpected wide subtraction on parent")
    return {"status":"full signed-domain conditional string result checked",
            "positiveClaimForAllNonpositiveOffsets":all(r["value"]==CORRECT for r in rows),
            "domain":{"lo":SMIN,"hi":0,"count":-SMIN+1,"literal":TEXT,"width":WIDTH,"expected":CORRECT},
            "partition":rows,"signedCutpoint":{"parentLastWrappedOffset":cut,"parentNextOffset":cut+1,
                "unwrappedDifferenceAtLast":length-cut,"unwrappedDifferenceAtNext":length-cut-1,
                "minimumMathematicalDifference":length,"maximumMathematicalDifference":length-SMIN},
            "offsetArithmetic":run.arithmetic,"wrongResultAndBoundaryWitnesses":witnesses,
            "negatedPostCallControl":{"claim":"returned value differs from abcdefg...","offset":0,
                                      "returned":post,"controlClaimTrue":False,
                                      "evidence":"Checked normal return on these class bytes. Independent JVM mode is control."},
            "certificateFalsifiers":controls,
            "methods":run.evidence(),"guardedJdkCalls":[list(x) for x in sorted(run.external)],
            "assumptions":["Initialized unmodified JVM classes and successful allocations",
                           "JVM signed-i32/signed-i64 arithmetic, comparisons, frames and invocation semantics",
                           "For concrete ASCII strings, String.length and charAt use UTF-16 code units, substring is half-open",
                           "Character surrogate predicates use the specified UTF-16 high and low ranges",
                           "Each new StringBuilder has a fresh identity, appends the indicated String, and toString preserves its characters"],
            "scope":"Exact input and default marker, width ten, normal returns, value equality. Unreachable JDK formatting, exception and recursive branches carry no runtime obligation here."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--side",choices=["parent","fix"],required=True)
    parser.add_argument("--jar",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--caller-class",type=Path,help="Bind P13SignedCaller.observe from the same job")
    parser.add_argument("--literal",default=TEXT,help="Exact registered ASCII input")
    args=parser.parse_args()
    pin=json.loads((HERE/"pin13.json").read_text())
    result={"case":13,"side":args.side,"receipt":pin["receipt"],"revision":pin[args.side]["revision"],
            "status":"open"}
    try:
        expected_caller(args.literal)
        result["checker"]={name:sha((HERE/name).read_bytes()) for name in
                           ("assure13.py","class13.py","signed13.py","pin13.json","P13SignedCaller.java")}
        result["caller"]=(verify_caller(args.caller_class) if args.caller_class
                          else {"binding":"direct call under the literal and descriptor registered in the checker"})
        raw=args.jar.read_bytes()
        with zipfile.ZipFile(io.BytesIO(raw)) as jar:
            result["archive"]=bound(jar,raw,pin[args.side])
            leaf=OWNER+".class"
            check(not any(n.startswith("META-INF/versions/") and n.endswith("/"+leaf) for n in jar.namelist()),
                  "Versioned StringUtils requires a deployment-specific view")
            cls=Class(jar.read(leaf))
        result["classSha256"]=cls.digest
        result.update(verified(args.side,cls))
        code=0
    except (OSError,ValueError,zipfile.BadZipFile,IndexError,KeyError,TypeError,AttributeError,StopIteration) as e:
        result.update(status="open",reason=str(e))
        code=1
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"side":args.side,"status":result["status"],"out":str(args.out)}))
    return code


if __name__=="__main__":
    sys.exit(main())
