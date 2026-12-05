"""Exact one-variable signed arithmetic and guarded transfer on the four selected JVM methods."""
from dataclasses import dataclass
import hashlib

from class13 import Unchecked, check

OWNER = "org/apache/commons/lang3/StringUtils"
STRING = "Ljava/lang/String;"
ENTRY = "(" + STRING + "II)" + STRING
MAIN = "(" + STRING + STRING + "II)" + STRING
SPLIT = "(" + STRING + "I)Z"
EMPTY = "(Ljava/lang/CharSequence;)Z"
DELEGATE = "(" + STRING + STRING + "I)" + STRING
REGISTRATION = [("abbreviate",ENTRY),("abbreviate",MAIN),("isEmpty",EMPTY),("splitsSurrogatePair",SPLIT),
                ("abbreviate",DELEGATE)]
SMIN, SMAX = -(2**31), 2**31-1


@dataclass(frozen=True)
class Number:
    slope: int
    intercept: int
    width: int = 32

    def at(self, x):
        return self.slope*x+self.intercept

    def bounds(self, domain):
        a,b = (self.at(x) for x in domain)
        return min(a,b), max(a,b)


def constant(value, width=32):
    return Number(0,value,width)


def exact(value):
    check(isinstance(value,Number) and value.slope == 0, "Helper requires one exact integer on its interval")
    return value.intercept


def restricted(domain, a, b, low, high):
    """Intersect the domain with low <= a*x+b <= high using integer floor/ceiling only."""
    lo,hi = domain
    if a < 0:
        return restricted(domain,-a,-b,-high,-low)
    if a == 0:
        return domain if low <= b <= high else None
    lo = max(lo,-((b-low)//a))
    hi = min(hi,(high-b)//a)
    return (lo,hi) if lo <= hi else None


def covered(whole, rows):
    intervals = sorted(rows)
    check(whole[0] <= whole[1] and intervals and intervals[0][0] == whole[0]
          and intervals[-1][1] == whole[1], "Partition omits an endpoint")
    next_value = whole[0]
    for lo,hi in intervals:
        check(lo == next_value and lo <= hi, "Gap or overlap in signed partition")
        next_value = hi+1


def wrap(domain, raw):
    """On each strip where the signed residue quotient is fixed, the wrapped value stays affine."""
    period = 2**raw.width
    lower,upper = -period//2,period//2-1
    minval,maxval = raw.bounds(domain)
    qlo,qhi = (minval-lower)//period,(maxval-lower)//period
    check(qhi-qlo < 8,"Outside the registered single-offset arithmetic cost")
    parts=[]
    for q in range(qlo,qhi+1):
        chunk = restricted(domain,raw.slope,raw.intercept,lower+q*period,upper+q*period)
        if chunk:
            result=Number(raw.slope,raw.intercept-q*period,raw.width)
            first,last=result.bounds(chunk)
            check(lower <= first <= last <= upper,"Invalid signed residue strip")
            parts.append((chunk,result,q))
    covered(domain,[part for part,_,_ in parts])
    return parts


def ordered(domain,left,right):
    check(isinstance(left,Number) and isinstance(right,Number) and left.width==right.width,
          "Invalid comparison widths")
    diff=Number(left.slope-right.slope,left.intercept-right.intercept,left.width)
    lo,hi=diff.bounds(domain)
    parts=[]
    for sign,lb,ub in [(-1,lo,min(hi,-1)),(0,0,0),(1,max(lo,1),hi)]:
        if lb<=ub:
            chunk=restricted(domain,diff.slope,diff.intercept,lb,ub)
            if chunk:
                parts.append((chunk,sign))
    covered(domain,[chunk for chunk,_ in parts])
    return parts


@dataclass(frozen=True)
class Reference:
    identity: int


@dataclass
class State:
    pc: int
    domain: tuple
    locals: dict
    stack: list
    heap: dict

    def branch(self,pc,domain):
        return State(pc,domain,dict(self.locals),list(self.stack),dict(self.heap))


def arity(desc):
    cursor=1
    count=0
    while desc[cursor] != ")":
        while desc[cursor] == "[":
            cursor += 1
        if desc[cursor] == "L":
            cursor=desc.index(";",cursor)+1
        else:
            check(desc[cursor] in "IZC","Unsupported parameter type")
            cursor += 1
        count += 1
    return count


class Transfer:
    def __init__(self,cls,narrow_lsub=False):
        check(cls.name==OWNER,"Wrong StringUtils class")
        self.body={}
        self.narrow_lsub=narrow_lsub
        self.reached={}
        self.external=set()
        self.arithmetic=[]
        for key in REGISTRATION:
            m=cls.methods[key]
            check(m.flags & 8 and not m.flags & (0x20|0x100|0x400) and not m.handlers,
                  "Expected unsynchronized static Java body with empty handler table")
            if key==("abbreviate",ENTRY) or key==("abbreviate",MAIN):
                check(m.flags & 1,"Required public entry is inaccessible")
            self.body[key]=(m,m.decoded())
            self.reached[key]=set()
        self.long_subtractions=[pc for pc,(op,_,_) in self.body["abbreviate",MAIN][1].items() if op=="lsub"]
        if narrow_lsub:
            check(len(self.long_subtractions)==1,"The narrowed control requires a unique long subtraction")

    def run(self,key,args,domain,heap=None,depth=0):
        check(depth<8 and key in self.body,"Uncovered recursion or project helper")
        method,code=self.body[key]
        check(len(args)==arity(method.desc),"Arity mismatch")
        work=[State(0,domain,dict(enumerate(args)),[],{} if heap is None else dict(heap))]
        results=[]
        while work:
            s=work.pop()
            pc=s.pc
            self.reached[key].add(pc)
            op,arg,nxt=code[pc]
            s.pc=nxt
            st=s.stack
            if op in ("iload","aload"):
                check(arg in s.locals,"Uninitialized local")
                v=s.locals[arg]
                check(isinstance(v,Number)==(op=="iload"),"Load category mismatch")
                st.append(v)
            elif op in ("istore","astore"):
                v=st.pop()
                check(isinstance(v,Number)==(op=="istore"),"Store category mismatch")
                s.locals[arg]=v
            elif op=="ldc":
                st.append(constant(arg) if type(arg)==int else arg)
            elif op=="aconst_null":
                st.append(None)
            elif op=="iconst":
                st.append(constant(arg))
            elif op=="dup":
                st.append(st[-1])
            elif op=="goto":
                s.pc=arg
            elif op in ("ifnull","ifnonnull"):
                v=st.pop()
                check(not isinstance(v,Number),"Reference branch on primitive")
                if (v is None)==(op=="ifnull"):
                    s.pc=arg
            elif op.startswith("if") or op=="lcmp":
                if op.startswith("if_icmp") or op=="lcmp":
                    right,left=st.pop(),st.pop()
                else:
                    right,left=constant(0),st.pop()
                check(left.width==(64 if op=="lcmp" else 32),"Branch category mismatch")
                for chunk,sign in ordered(s.domain,left,right):
                    if op=="lcmp":
                        dest=s.branch(nxt,chunk)
                        dest.stack.append(constant(sign))
                    else:
                        suffix=op.removeprefix("if_icmp") if op.startswith("if_icmp") else op.removeprefix("if")
                        predicates={"eq":sign==0,"ne":sign!=0,"lt":sign<0,"le":sign<=0,"gt":sign>0,"ge":sign>=0}
                        check(suffix in predicates,"Unsupported comparison")
                        dest=s.branch(arg if predicates[suffix] else nxt,chunk)
                    work.append(dest)
                continue
            elif op=="i2l":
                v=st.pop()
                check(isinstance(v,Number) and v.width==32,"i2l requires signed int")
                st.append(Number(v.slope,v.intercept,64))
            elif op in ("isub","iadd","lsub","iinc"):
                if op=="iinc":
                    local,delta=arg
                    left,right=s.locals[local],constant(delta)
                else:
                    right,left=st.pop(),st.pop()
                width=64 if op=="lsub" else 32
                check(left.width==right.width==width,"Arithmetic category mismatch")
                sign=-1 if op.endswith("sub") else 1
                narrow=self.narrow_lsub and key==("abbreviate",MAIN) and pc in self.long_subtractions
                raw=Number(left.slope+sign*right.slope,left.intercept+sign*right.intercept,32 if narrow else width)
                for chunk,value,q in wrap(s.domain,raw):
                    dest=s.branch(nxt,chunk)
                    v=Number(value.slope,value.intercept,width) if narrow else value
                    if raw.slope:
                        self.arithmetic.append({"method":key[0]+key[1],"pc":pc,"operation":op,
                            "signedWidth":raw.width,"interval":list(chunk),"quotient":q,
                            "rawSlope":raw.slope,"rawIntercept":raw.intercept,
                            "signedSlope":v.slope,"signedIntercept":v.intercept})
                    if op=="iinc":
                        dest.locals[local]=v
                    else:
                        dest.stack.append(v)
                    work.append(dest)
                continue
            elif op=="new":
                check(arg=="java/lang/StringBuilder","Unexpected reachable allocation: "+arg)
                ref=Reference(len(s.heap))
                s.heap[ref.identity]=None
                st.append(ref)
            elif op.startswith("invoke"):
                owner,name,desc=arg
                n=arity(desc)
                arguments=st[-n:] if n else []
                if n:
                    del st[-n:]
                receiver=None if op=="invokestatic" else st.pop()
                if owner==OWNER:
                    check(op=="invokestatic","Expected static project helper")
                    for subdomain,val,subheap in self.run((name,desc),arguments,s.domain,s.heap,depth+1):
                        dest=s.branch(nxt,subdomain)
                        dest.heap=subheap
                        dest.stack.append(val)
                        work.append(dest)
                    continue
                self.external.add((op,owner,name,desc))
                val=self.jdk(op,owner,name,desc,receiver,arguments,s.heap)
                if not desc.endswith(")V"):
                    st.append(val)
            elif op in ("ireturn","areturn"):
                val=st.pop()
                check(not st and isinstance(val,Number)==(op=="ireturn"),"Return category mismatch")
                results.append((s.domain,val,s.heap))
                continue
            else:
                raise Unchecked(f"Unsupported reachable instruction {method.name}:{pc} {op}")
            work.append(s)
        covered(domain,[chunk for chunk,_,_ in results])
        return results

    def jdk(self,op,owner,name,desc,receiver,args,heap):
        call=(op,owner,name,desc)
        if call in {("invokevirtual","java/lang/String","length","()I"),
                    ("invokeinterface","java/lang/CharSequence","length","()I")}:
            check(isinstance(receiver,str) and receiver.isascii(),"ASCII String length guard")
            return constant(len(receiver))
        if call==("invokevirtual","java/lang/String","charAt","(I)C"):
            i=exact(args[0])
            check(isinstance(receiver,str) and receiver.isascii() and 0<=i<len(receiver),"charAt bounds")
            return constant(ord(receiver[i]))
        if call in {("invokestatic","java/lang/Character","isHighSurrogate","(C)Z"),
                    ("invokestatic","java/lang/Character","isLowSurrogate","(C)Z")}:
            v=exact(args[0])
            check(0<=v<65536,"char range")
            lo,hi=(0xd800,0xdbff) if name=="isHighSurrogate" else (0xdc00,0xdfff)
            return constant(int(lo<=v<=hi))
        if call in {("invokevirtual","java/lang/String","substring","(I)"+STRING),
                    ("invokevirtual","java/lang/String","substring","(II)"+STRING)}:
            check(isinstance(receiver,str) and receiver.isascii(),"ASCII substring guard")
            i=exact(args[0])
            end=exact(args[1]) if len(args)==2 else len(receiver)
            check(0<=i<=end<=len(receiver),"substring bounds")
            return receiver[i:end]
        if owner=="java/lang/StringBuilder":
            check(isinstance(receiver,Reference) and receiver.identity in heap,"Builder receiver")
            cell=receiver.identity
            if call==("invokespecial",owner,"<init>","()V"):
                check(heap[cell] is None,"Builder initialized twice")
                heap[cell]=""
                return None
            check(isinstance(heap[cell],str),"Uninitialized StringBuilder")
            if call==("invokevirtual",owner,"append","("+STRING+")Ljava/lang/StringBuilder;"):
                check(isinstance(args[0],str) and args[0].isascii(),"Non-ASCII or null append")
                heap[cell]+=args[0]
                return receiver
            if call==("invokevirtual",owner,"toString","()"+STRING):
                return heap[cell]
        raise Unchecked("Unmodeled reached JDK operation "+repr(call))

    def evidence(self):
        out=[]
        for key,(m,code) in self.body.items():
            reached=self.reached[key]
            out.append({"method":m.owner+"."+m.name+m.desc,"codeSha256":hashlib.sha256(m.code).hexdigest(),
                        "completeInstructionCount":len(code),"handlerCount":len(m.handlers),
                        "reachablePCs":sorted(reached),"unreachablePCs":sorted(set(code)-reached),
                        "calls":[{"pc":pc,"kind":op,"owner":arg[0],"name":arg[1],"descriptor":arg[2],
                                  "reachable":pc in reached}
                                 for pc,(op,arg,_) in code.items() if op.startswith("invoke")]})
        return out
