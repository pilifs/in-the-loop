"""Translate the reference expressions used in the release proof to Lean and reopen the original kernel laws."""
import os
from pathlib import Path
import time
from codec_transition import blocks,finish,key,rot,word
from measure import ROOT,checked,launch,read,sha
from targets import runtime


class LeanWords:
    operators={'bvadd':'+','bvsub':'-','bvmul':'*','bvor':'|||','bvxor':'^^^','bvand':'&&&',
               'bvshl':'<<<','bvlshr':'>>>'}

    def op(self,op,a,b):
        def term(x):
            return f'(0x{x & 0xffffffff:08x} : BitVec 32)' if type(x) is int else x
        if a==0 and op in ('bvadd','bvor','bvxor'):
            return b
        if b==0 and op in ('bvadd','bvsub','bvor','bvxor','bvshl','bvlshr'):
            return a
        if op in ('bvshl','bvlshr'):
            if type(b)!=int:
                raise ValueError('symbolic shift in Lean reference template')
            return f'({term(a)} {self.operators[op]} {b%32})'
        return f'({term(a)} {self.operators[op]} {term(b)})'


def statements():
    m=LeanWords()
    out=['import StreamHash','open StreamHash','namespace ReleasedStream']
    for n in (13,15):
        out.append(f'theorem rot{n} (h : Word) : {rot(m,"h",n)} = h.rotateLeft {n} := by bv_decide')
    names=['a','b','c','d']
    signed=[f'({x}.signExtend 32)' for x in names]
    for n in range(1,5):
        params=' '.join(names[:n])
        packed=' ++ '.join(names[:n][::-1])
        rhs=f'({packed}).zeroExtend 32' if n!=4 else f'({packed})'
        out.append(f'theorem pack{n} ({params} : Byte) : {word(m,signed[:n])} = {rhs} := by bv_decide')
    out.append(f'theorem keyed (h : Word) : {key(m,"h")} = key h := by simp only [key, rot15]')
    h,_=blocks(m,'h',signed)
    out.append(f'theorem mixed (h : Word) (a b c d : Byte) : {h} = block h a b c d := by\n  unfold block\n  rw [pack4, keyed, rot13]')
    for n in range(4):
        params=' ('+' '.join(names[:n])+' : Byte)' if n else ''
        tail=['.zero','.one a','.two a b','.three a b c'][n]
        expression=finish(m,'h',signed[:n],'count')
        used = ["finish", "finalMix", f"pack{n}", "keyed"]
        proof = ("simp only [" + ", ".join(used) + "]" if n else
                 "have empty : h ^^^ count = (h ^^^ (0 : Word)) ^^^ count := by bv_decide\n"
                 "  first | exact congrArg finalMix empty | simp only [finish, finalMix] <;> bv_decide")
        out.append(f'theorem end{n} (h count : Word){params} : {expression} = finish ⟨h, {tail}⟩ count := by\n  {proof}')
    out+=['#check arbitrary_stream','#check reset_stream','#print axioms mixed','#print axioms end3','end ReleasedStream']
    return '\n'.join(out)+'\n'


def prove_model(work,dest,home,deadline):
    orig=read(ROOT/'verification/beyond-jbmc/assurance/codec-sequence/receipt.json')
    lean=Path.home()/'.elan/toolchains/leanprover--lean4---v4.36.0/bin/lean'
    checked(lean,orig['proverSha256'])
    src=checked(ROOT/'lib/benchmark/beyond-jbmc/extended/StreamHash.lean',orig['modelSha256'])
    (work/'StreamHash.lean').write_bytes(src.read_bytes())
    (work/'Bridge.lean').write_text(statements())
    (dest/'Bridge.lean').write_text(statements())
    env={**runtime._verifier_env({'home':str(home)}),'LEAN_PATH':str(work),'PATH':str(lean.parent)+':/usr/bin:/bin'}
    records={}
    for label,cmd in [('kernel-model',[lean,'-o','StreamHash.olean','StreamHash.lean']),('kernel-bridge',[lean,'Bridge.lean'])]:
        rec=launch(cmd,work,dest,label,min(deadline-time.monotonic()-3,120),env)
        records[label]=rec
        if rec['exit']!=0:
            return {'status':'open','first':(dest/rec['stdout']).read_text()[-1900:],'executions':records}
    return {'status':'established','proverSha256':sha(lean),'modelSha256':sha(src),'generatedSha256':sha(dest/'Bridge.lean'),'executions':records}
