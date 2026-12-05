"""Execute the used JVM integer/heap instructions over symbolic words and bounded concrete shapes."""
import hashlib
import itertools
import os
from pathlib import Path
import re
import struct
import time
import zipfile

from measure import ROOT, checked, launch, read, sha
from targets import runtime, runtime_jar

MURMUR="org/apache/commons/codec/digest/MurmurHash3"
INC=MURMUR+"$IncrementalHash32x86"
MASK=0xffffffff


def signed(a):
    return ((a+0x80000000)&MASK)-0x80000000


class Algebra:
    """32-bit arithmetic terms. The solver checks every non-identical proposed equality."""
    def __init__(self):
        self.nodes={}
        self.commands=[]
        self.equalities={}
        self.variables=set()

    def var(self,name,bits=32):
        if name not in self.variables:
            self.variables.add(name)
            self.commands.append(f"(declare-fun {name} () (_ BitVec {bits}))")
        return name

    @staticmethod
    def term(x):
        return f"#x{x&MASK:08x}" if type(x) is int else x

    def expr(self,opcode,*args):
        key=(opcode,*args)
        if key not in self.nodes:
            name=f"t{len(self.nodes)}"
            self.commands.append(f"(define-fun {name} () (_ BitVec 32) ({opcode} {' '.join(map(self.term,args))}))")
            self.nodes[key]=name
        return self.nodes[key]

    def op(self,op,a,b):
        if type(a) is int and type(b) is int:
            k=b&31
            value={'bvadd':lambda:a+b,'bvsub':lambda:a-b,'bvmul':lambda:a*b,'bvor':lambda:a|b,
                   'bvxor':lambda:a^b,'bvand':lambda:a&b,'bvshl':lambda:a<<k,
                   'bvlshr':lambda:(a&MASK)>>k,'bvashr':lambda:signed(a)>>k}[op]()
            return signed(value)
        if op in ('bvshl','bvlshr','bvashr'):
            if type(b) is not int:
                b=self.op('bvand',b,31)
            else:
                b&=31
        if b==0 and op in ('bvadd','bvsub','bvor','bvxor','bvshl','bvlshr','bvashr'):
            return a
        if a==0 and op in ('bvadd','bvor','bvxor'):
            return b
        if a==b and op=='bvxor':
            return 0
        if op in ('bvor','bvand','bvxor','bvadd','bvmul') and str(a)>str(b):
            a,b=b,a
        return self.expr(op,a,b)

    def same(self,a,b,site):
        if a==b:
            return
        if type(a) is int and type(b) is int:
            raise ValueError(f"{site}: {a} differs from {b}")
        self.equalities.setdefault(tuple(sorted((self.term(a),self.term(b)))),site)

    def run(self,work,dest,home,deadline):
        source=dest/'transition.smt2'
        lines=['(set-logic QF_BV)',*self.commands]
        for a,b in self.equalities:
            lines+=['(push 1)',f'(assert (distinct {a} {b}))','(check-sat)','(pop 1)']
        source.write_text('\n'.join(lines)+'\n')
        exe=Path.home()/'tools/z3/z3-5.3.3-x64-glibc-2.39/bin/z3'
        checked(exe,'fcd0ca765d1c0b4eac776f442ec0f10294b9a6416be91fad4e52fa19012c8d01')
        ran=launch([exe,'-smt2',source],work,dest,'z3',deadline-time.monotonic()-3,
                   runtime._verifier_env({'home':str(home)}))
        answers=(dest/ran['stdout']).read_text().splitlines()
        why=next((site+': '+answer for site,answer in zip(self.equalities.values(),answers) if answer!='unsat'),None)
        if ran['exit']!=0 or len(answers)!=len(self.equalities):
            why=why or 'solver did not close every formula'
        return ran,why


class Array(list):
    pass


class Receiver:
    def __init__(self,name):
        self.owner=name
        self.fields={}


class JVM:
    def __init__(self,cp,home,math):
        self.math=math
        self.methods={}
        self.pool={}
        self.classes={}
        self.visited={}
        self.sites=set()
        for name in (INC,MURMUR,'Incremental','java/lang/Integer','java/lang/Object'):
            if name.startswith('java/'):
                with zipfile.ZipFile(home/'jmods/java.base.jmod') as z:
                    data=z.read('classes/'+name+'.class')
            else:
                data=next((raw for path in cp if (raw:=runtime_jar.read_class(path,name)) is not None),None)
                if not data:
                    raise ValueError('missing original class '+name)
            if runtime_jar.this_class(data)!=name:
                raise ValueError('wrong class '+name)
            self.classes[name]=hashlib.sha256(data).hexdigest()
            pool,methods,_=runtime_jar._declarations(data,with_code=True)
            self.methods[name]=methods
            self.pool[name]=pool
        for name in (INC,MURMUR,'Incremental'):
            if ('<clinit>','()V') in self.methods[name]:
                raise ValueError('unproved class initialization '+name)

    def call(self,owner,method,desc,args):
        key=owner+'.'+method+desc
        if owner=='java/lang/System' and method=='arraycopy' and desc=='(Ljava/lang/Object;ILjava/lang/Object;II)V':
            a,i,b,j,n=args
            if not isinstance(a,Array) or not isinstance(b,Array) or not 0<=i<=len(a) or not 0<=j<=len(b) or not 0<=n<=min(len(a)-i,len(b)-j):
                raise ValueError('arraycopy frame or bounds')
            b[j:j+n]=a[i:i+n]
            return
        if owner=='[B' and method=='clone' and desc=='()Ljava/lang/Object;' and isinstance(args[0],Array):
            return Array(args[0])
        if owner not in self.methods or (method,desc) not in self.methods[owner]:
            raise ValueError('unbound '+key)
        flags,code,handlers=self.methods[owner][method,desc]
        if handlers or not code:
            raise ValueError('unsupported handlers or body '+key)
        self.visited[key]=hashlib.sha256(code).hexdigest()
        pool=self.pool[owner]
        loc=dict(enumerate(args))
        stack=[]
        pc=0
        fuel=10000
        def constant(idx):
            tag,x=pool[idx]
            if tag!=3:
                raise ValueError(key+' non-integer ldc')
            return int.from_bytes(x,'big',signed=True)
        def ref(idx):
            tag,(c,nt)=pool[idx]
            _,(n,d)=pool[nt]
            return runtime_jar._class_name(pool,c),pool[n][1],pool[d][1]
        while fuel>0:
            fuel-=1
            start=pc
            o=code[pc]
            pc+=1
            self.sites.add((key,start))
            if o==0x01:
                stack.append(None)
            elif 0x02<=o<=0x08:
                stack.append(o-3)
            elif o in (0x10,0x11):
                n=o-15
                stack.append(int.from_bytes(code[pc:pc+n],'big',signed=True))
                pc+=n
            elif o in (0x12,0x13):
                n=o-17
                stack.append(constant(int.from_bytes(code[pc:pc+n],'big')))
                pc+=n
            elif o in (0x15,0x19):
                stack.append(loc[code[pc]])
                pc+=1
            elif 0x1a<=o<=0x1d:
                stack.append(loc[o-0x1a])
            elif 0x2a<=o<=0x2d:
                stack.append(loc[o-0x2a])
            elif o in (0x36,0x3a):
                loc[code[pc]]=stack.pop()
                pc+=1
            elif 0x3b<=o<=0x3e:
                loc[o-0x3b]=stack.pop()
            elif 0x4b<=o<=0x4e:
                loc[o-0x4b]=stack.pop()
            elif o==0x33:
                i=stack.pop()
                a=stack.pop()
                if not isinstance(a,Array) or type(i)!=int or not 0<=i<len(a):
                    raise ValueError(f'{key}@{start} baload bounds')
                stack.append(a[i])
            elif o==0xbe:
                a=stack.pop()
                if not isinstance(a,Array):
                    raise ValueError('arraylength on non-array')
                stack.append(len(a))
            elif o==0x59:
                stack.append(stack[-1])
            elif o==0x5a:
                stack.insert(-2,stack[-1])
            elif o in (0x60,0x64,0x68,0x78,0x7a,0x7c,0x7e,0x80,0x82):
                op={0x60:'bvadd',0x64:'bvsub',0x68:'bvmul',0x78:'bvshl',0x7a:'bvashr',0x7c:'bvlshr',0x7e:'bvand',0x80:'bvor',0x82:'bvxor'}[o]
                b=stack.pop()
                stack.append(self.math.op(op,stack.pop(),b))
            elif o==0x74:
                stack.append(self.math.op('bvsub',0,stack.pop()))
            elif o==0x84:
                i=code[pc]
                loc[i]=self.math.op('bvadd',loc[i],int.from_bytes(code[pc+1:pc+2],'big',signed=True))
                pc+=2
            elif o in (*range(0x99,0xa5),0xa7,0xc6,0xc7):
                jump=int.from_bytes(code[pc:pc+2],'big',signed=True)
                pc+=2
                if o==0xa7:
                    taken=True
                elif o in (0xc6,0xc7):
                    taken=(stack.pop() is None)==(o==0xc6)
                else:
                    b=stack.pop() if o>=0x9f else 0
                    a=stack.pop()
                    cond=(o-0x99)%6
                    if not(type(a) is int and type(b) is int):
                        if cond not in (0,1):
                            raise ValueError(f'{key}@{start} symbolic branch')
                        self.math.same(a,b,f'{key}@{start}')
                        taken=cond==0
                    else:
                        taken=(a==b,a!=b,a<b,a>=b,a>b,a<=b)[cond]
                if taken:
                    pc=start+jump
            elif o==0xaa:
                pos=(pc+3)&~3
                default,low,high=struct.unpack_from('>iii',code,pos)
                v=stack.pop()
                if type(v) is not int:
                    raise ValueError('symbolic tableswitch')
                jump=struct.unpack_from('>i',code,pos+12+4*(v-low))[0] if low<=v<=high else default
                pc=start+jump
            elif o in (0xac,0xb0):
                return stack.pop()
            elif o==0xb1:
                return
            elif o==0xbb:
                cls=runtime_jar._class_name(pool,int.from_bytes(code[pc:pc+2],'big'))
                pc+=2
                if cls!=INC:
                    raise ValueError(f'{key}@{start} unexpected allocation '+cls)
                stack.append(Receiver(cls))
            elif o==0xbc:
                n=stack.pop()
                if code[pc]!=8 or type(n)!=int or n<0:
                    raise ValueError('invalid byte array allocation')
                pc+=1
                stack.append(Array([0]*n))
            elif o==0xc0:
                cls=runtime_jar._class_name(pool,int.from_bytes(code[pc:pc+2],'big'))
                pc+=2
                if cls!='[B' or not isinstance(stack[-1],Array):
                    raise ValueError('unchecked cast '+cls)
            elif o in (0xb4,0xb5):
                clas,n,typ=ref(int.from_bytes(code[pc:pc+2],'big'))
                pc+=2
                v=stack.pop() if o==0xb5 else None
                obj=stack.pop()
                if not isinstance(obj,Receiver) or obj.owner!=clas or clas!=INC:
                    raise ValueError('receiver or field binding')
                if o==0xb5:
                    obj.fields[n]=v
                else:
                    stack.append(obj.fields.get(n,0 if typ=='I' else None))
            elif o in (0xb6,0xb7,0xb8):
                clas,n,d=ref(int.from_bytes(code[pc:pc+2],'big'))
                pc+=2
                count=len(re.findall(r'\[*(?:L[^;]+;|[ZBISCF])',d[1:d.index(')')]))+(o!=0xb8)
                params=[stack.pop() for _ in range(count)][::-1]
                if o==0xb6 and clas!='[B' and (not isinstance(params[0],Receiver) or params[0].owner!=clas):
                    raise ValueError('unbound virtual receiver '+clas+'.'+n)
                v=self.call(clas,n,d,params)
                if d[d.index(')')+1:]!='V':
                    stack.append(v)
            else:
                raise ValueError(f'{key}@{start} unsupported instruction 0x{o:02x}')
        raise ValueError('unwinding '+key)


def word(m,bs):
    value=0
    for i,b in enumerate(bs):
        value=m.op('bvor',value,m.op('bvshl',m.op('bvand',b,255),8*i))
    return value


def rot(m,h,n):
    return m.op('bvor',m.op('bvshl',h,n),m.op('bvlshr',h,32-n))


def key(m,w):
    return m.op('bvmul',rot(m,m.op('bvmul',w,signed(0xcc9e2d51)),15),0x1b873593)


def blocks(m,h,bs):
    for i in range(0,len(bs)-3,4):
        h=m.op('bvadd',m.op('bvmul',rot(m,m.op('bvxor',h,key(m,word(m,bs[i:i+4]))),13),5),signed(0xe6546b64))
    return h,bs[len(bs)//4*4:]


def finish(m,h,tail,count):
    h=m.op('bvxor',m.op('bvxor',h,key(m,word(m,tail)) if tail else 0),count)
    for shift,prime in [(16,0x85ebca6b),(13,0xc2b2ae35)]:
        h=m.op('bvmul',m.op('bvxor',h,m.op('bvlshr',h,shift)),signed(prime))
    return m.op('bvxor',h,m.op('bvlshr',h,16))


def check_guards(vm,m,method,n):
    """Symbolically follow the caller's whole guard to its first allocation or clone."""
    # Only integer arguments of valid(), chunks() and resetThree() reach this fragment.
    def prefix(name,args):
        desc={'valid':'([BII)Z','chunks':'([BIIII)Z','resetThree':'([BIII)Z'}[name]
        _,code,handlers=vm.methods['Incremental'][name,desc]
        if handlers:
            raise ValueError('guard with exception handlers')
        reach=[]
        answers=[]
        def walk(pc,stack,cond,fuel):
            if fuel==0:
                raise ValueError('cyclic guard')
            o=code[pc]
            i=pc+1
            if o in (0xbb,0xb6):
                reach.append(cond)
                return
            if o==0xac:
                v=stack[-1]
                if v not in (0,1):
                    raise ValueError('nonconstant vacuous return')
                if name!='valid' and v!=1:
                    raise ValueError('incorrect guard exit')
                if v==1:
                    answers.append(cond)
                return
            if 0x02<=o<=0x08:
                stack.append(o-3)
            elif 0x1a<=o<=0x1d:
                stack.append(args[o-0x1a])
            elif 0x2a<=o<=0x2d:
                stack.append(args[o-0x2a])
            elif o in (0x15,0x19):
                stack.append(args[code[i]])
                i+=1
            elif o==0xbe:
                if stack.pop()!='array':
                    raise ValueError('guard read an unknown array')
                stack.append(n)
            elif o==0x64:
                b=stack.pop()
                stack.append(m.op('bvsub',stack.pop(),b))
            elif o==0xb8:
                idx=int.from_bytes(code[i:i+2],'big')
                i+=2
                pool=vm.pool['Incremental']
                tag,(c,t)=pool[idx]
                v,ds=pool[t][1]
                if (runtime_jar._class_name(pool,c),pool[v][1],pool[ds][1])!=('Incremental','valid','([BII)Z'):
                    raise ValueError('unknown guard call')
                vals=stack[-3:]
                del stack[-3:]
                _,okay=prefix('valid',vals)
                stack.append(f'(ite {okay} #x00000001 #x00000000)')
            elif o==0xa7:
                walk(pc+int.from_bytes(code[i:i+2],'big',signed=True),stack,cond,fuel-1)
                return
            elif o in (*range(0x99,0xa5),0xc6,0xc7):
                target=pc+int.from_bytes(code[i:i+2],'big',signed=True)
                i+=2
                if o in (0xc6,0xc7):
                    if stack.pop()!='array':
                        raise ValueError('unexpected guard reference')
                    predicate='false' if o==0xc6 else 'true'
                else:
                    b=stack.pop() if o>=0x9f else 0
                    a=stack.pop()
                    op=('=','distinct','bvslt','bvsge','bvsgt','bvsle')[(o-0x99)%6]
                    predicate=f'({op} {m.term(a)} {m.term(b)})'
                walk(target,stack.copy(),f'(and {cond} {predicate})',fuel-1)
                walk(i,stack,f'(and {cond} (not {predicate}))',fuel-1)
                return
            else:
                raise ValueError(f'guard {name}@{pc} opcode 0x{o:02x}')
            walk(i,stack,cond,fuel-1)
        walk(0,[], 'true',96)
        return ('(or '+' '.join(reach)+')' if reach else 'false',
                '(or '+' '.join(answers)+')' if answers else 'false')
    args=[m.var(x) for x in ('offset','length','split','seed')]
    positive=lambda v:f'(bvsge {v} #x00000000)'
    length=m.term(n)
    if method=='chunks':
        o,l,s,seed=args
        wanted=f'(and {positive(o)} {positive(l)} (bvsle {o} {length}) (bvsle {l} (bvsub {length} {o})) {positive(s)} (bvsle {s} {l}))'
        active,early=prefix(method,['array',*args])
    else:
        a,b,seed=args[:3]
        wanted=f'(and {positive(a)} (bvsle {a} {b}) (bvsle {b} {length}))'
        active,early=prefix(method,['array',a,b,seed])
    as_word=lambda q:f'(ite {q} #x00000001 #x00000000)'
    m.same(as_word(active),as_word(wanted),f'{method} admitted guard n={n}')
    m.same(as_word(early),as_word('(not '+wanted+')'),f'{method} vacuous guard n={n}')


def prove(row,data,work,dest,deadline):
    folder,home,plan,cp,argv,binding,prep=data
    kernel=read(ROOT/'verification/beyond-jbmc/assurance/codec-sequence/receipt.json')
    checked(ROOT/'lib/benchmark/beyond-jbmc/extended/StreamHash.lean',kernel['modelSha256'])
    m=Algebra()
    vm=JVM(cp,home,m)
    payload=Array([m.expr('(_ sign_extend 24)',m.var('b'+str(i),8)) for i in range(8)])
    pending=Array([m.expr('(_ sign_extend 24)',m.var('old'+str(i),8)) for i in range(3)])
    seed=m.var('seed')
    h=m.var('hash')
    count=m.var('quotient')
    counts={'restart':0,'zeroLength':0,'buffer':0,'crossing':0,'directBlock':0,'tail':0,'end':0,'oneShot':0,'public':0}
    def receiver(live):
        obj=Receiver(INC)
        obj.fields.update(hash=h,totalLen=m.op('bvadd',m.op('bvshl',count,2),live),
                          unprocessedLength=live,unprocessed=Array(pending))
        return obj
    for live in range(4):
        state=receiver(live)
        old=state.fields['unprocessed']
        vm.call(INC,'start','(I)V',[state,seed])
        for key_,expected in [('hash',seed),('unprocessedLength',0),('totalLen',0)]:
            m.same(state.fields[key_],expected,'start '+key_)
        if state.fields['unprocessed'] is not old or len(old)!=3:
            raise ValueError('restart buffer frame')
        counts['restart']+=1
        for off in range(9):
            for n in range(9-off):
                state=receiver(live)
                f=state.fields
                buf=f['unprocessed']
                a=Array(payload)
                total=m.op('bvadd',f['totalLen'],n)
                want,tail=blocks(m,h,pending[:live]+payload[off:off+n])
                vm.call(INC,'add','([BII)V',[state,a,off,n])
                if buf is not f['unprocessed'] or len(buf)!=3 or a!=payload:
                    raise ValueError('array/receiver frame after add')
                m.same(f['hash'],want,'add accumulator')
                m.same(f['totalLen'],total,'add modular count')
                m.same(f['unprocessedLength'],len(tail),'live tail length')
                for i,b in enumerate(tail):
                    m.same(buf[i],b,'live tail order')
                before=dict(f)
                copy=tuple(buf)
                end=vm.call(INC,'end','()I',[state])
                m.same(end,finish(m,want,tail,total),'nonmutating end')
                if before!=f or copy!=tuple(buf):
                    raise ValueError('end modified receiver or buffer')
                counts['end']+=1
                counts['zeroLength']+=n==0
                counts['buffer']+=0<n<4-live
                counts['crossing']+=live>0 and n>=4-live
                counts['directBlock']+=n-(4-live if live and n>=4-live else 0)>=4
                counts['tail']+=bool(tail)
    for off in range(9):
        for n in range(9-off):
            a=Array(payload)
            want,tail=blocks(m,seed,payload[off:off+n])
            answer=vm.call(MURMUR,'hash32x86','([BIII)I',[a,off,n,seed])
            m.same(answer,finish(m,want,tail,n),'released one-shot')
            if a!=payload:
                raise ValueError('one-shot wrote input')
            counts['oneShot']+=1
    name='chunks' if row['id'].startswith('chunks') else 'resetThree'
    desc='([BIIII)Z' if name=='chunks' else '([BIII)Z'
    for n in range(9):
        check_guards(vm,m,name,n)
        shapes=((o,l,s) for o in range(n+1) for l in range(n-o+1) for s in range(l+1)) if name=='chunks' else itertools.combinations_with_replacement(range(n+1),2)
        for shape in shapes:
            a=Array(payload[:n])
            answer=vm.call('Incremental',name,desc,[a,*shape,seed])
            m.same(answer,1,name+' caller return')
            if name=='chunks' and a!=payload[:n]:
                raise ValueError('caller array frame')
            counts['public']+=1
    ran,why=m.run(work,dest,home,deadline)
    return dict(binding=binding,targetPreparationSeconds=prep,classes=vm.classes,methods=vm.visited,
                visitedInstructions=len(vm.sites),counts=counts,distinctUniversalEqualities=len(m.equalities),
                execution=ran,formulaSha256=sha(dest/'transition.smt2'),modelSha256=kernel['modelSha256'],
                trusted=['JVM verified class files, exact allocated receiver, successful JDK class initialization',
                         'JVM byte array allocation, clone and System.arraycopy with checked bounds and disjoint receiver frame',
                         '32-bit bit-vector arithmetic, the pinned Z3 solver, and the retained Lean model laws'],
                observation={'status':'open' if why else 'established','firstBlocker':why,'domain':row['domain']})


def pilot(row, data, work, dest, deadline):
    """Check the crossing and restart implications independently of public-caller composition."""
    _,home,_,cp,_,binding,prep=data
    m=Algebra()
    vm=JVM(cp,home,m)
    h=m.var('accumulator')
    seed=m.var('new_seed')
    q=m.var('count_quotient')
    old=Array(m.expr('(_ sign_extend 24)',m.var(f'live{i}',8)) for i in range(3))
    incoming=Array(m.expr('(_ sign_extend 24)',m.var(f'input{i}',8)) for i in range(8))
    shapes=[]
    for mode in ('crossing','restart'):
        for live in range(1,4):
            for offset in (range(9-(4-live)) if mode=='crossing' else [0]):
                count=m.op('bvadd',m.op('bvshl',q,2),live)
                obj=Receiver(INC)
                obj.fields.update(hash=h,unprocessedLength=live,totalLen=count,unprocessed=Array(old))
                buf=obj.fields['unprocessed']
                a=Array(incoming)
                if mode=='crossing':
                    n=4-live
                    vm.call(INC,'add','([BII)V',[obj,a,offset,n])
                    expected,_=blocks(m,h,old[:live]+a[offset:offset+n])
                    m.same(obj.fields['totalLen'],m.op('bvadd',count,n),'crossing/count')
                else:
                    vm.call(INC,'start','(I)V',[obj,seed])
                    expected=seed
                    m.same(obj.fields['totalLen'],0,'restart/count')
                m.same(obj.fields['unprocessedLength'],0,mode+'/live')
                m.same(obj.fields['hash'],expected,mode+'/accumulator')
                if a!=incoming or obj.fields['unprocessed'] is not buf or len(buf)!=3:
                    raise ValueError(mode+' frame')
                shapes.append({'transition':mode,'live':live,'off':offset})
    ran,why=m.run(work,dest,home,deadline)
    return dict(binding=binding,targetPreparationSeconds=prep,execution=ran,classes=vm.classes,methods=vm.visited,
                formulaSha256=sha(dest/'transition.smt2'),distinctUniversalEqualities=len(m.equalities),
                observation={'status':'open' if why else 'established','firstBlocker':why,'shapes':shapes,
                             'premise':'Exact selected receiver, three-byte disjoint buffer, arbitrary accumulator, seed and ordered live bytes; count modulo 2^32 ends in the live length.'})
