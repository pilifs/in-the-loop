"""Matched arms, using the original numbered target's exact invocation and artifact order."""
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import time

from measure import HERE, ROOT, REG, checker_source, checked, launch, read, save, sha
import checker_output
from targets import interval_cover, runtime, workflow


def intervals(number):
    if number == "341":
        items = [(word.encode().hex(), 1 << max(0,len(word.encode())-1))
                 for length in range(4) for chars in itertools.product(("A","é","😀"),repeat=length)
                 for word in ["".join(chars)]]
    else:
        items = [(f"{seed}/{size}", 1 << max(0,size-1)) for seed in (0,-1) for size in range(18)]
    cells, at = [], 0
    for label, width in items:
        cells.append({"label":label,"lo":at,"hi":at+width})
        at += width
    return cells


def expected_cells(number):
    # Decode the original selector independently of the generator's nested loops.
    if number == "649":
        cells = []
        for code in range(262144):
            seed_index, local = divmod(code,131072)
            size = local.bit_length()
            mask = 0 if size==0 else local ^ (1 << (size-1))
            if mask==0:
                cells.append(dict(label=f"{-seed_index}/{size}",lo=code,hi=code))
            if cells[-1]["lo"]+mask!=code:
                raise ValueError("XXH32 inverse map")
            cells[-1]["hi"]=code+1
        return cells
    from importlib.util import spec_from_file_location,module_from_spec
    p=ROOT/"examples/341-utf8-chunk-boundaries/controls/oracle.py"
    spec=spec_from_file_location("original_utf8_oracle",p)
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    cells=[]
    for code,(word,mask) in enumerate(module.domain()):
        if mask==0:
            cells.append(dict(label=word.encode().hex(),lo=code,hi=code))
        if code!=cells[-1]["lo"]+mask:
            raise ValueError("UTF-8 inverse map")
        cells[-1]["hi"]=code+1
    return cells


def verify_utf_map(folder,home,cp,work,dest,cells):
    env=runtime._verifier_env({"home":str(home)})
    classes=work/"map-classes"
    classes.mkdir()
    launch1=launch([home/"bin/javac","-J-XX:-UsePerfData","-proc:none","-cp",os.pathsep.join(map(str,cp)),"-d",classes,
                    folder/"controls/SelectorMap.java"],work,dest,"compile-map",30,env)
    if launch1["exit"]!=0:
        raise ValueError("cannot compile original selector observer")
    observation=launch([home/"bin/java","-XX:-UsePerfData","-cp",os.pathsep.join(map(str,[classes,*cp])),"chunks.SelectorMap"],
                       work,dest,"selector-map",30,env)
    got=(dest/observation["stdout"]).read_text().splitlines()
    want=[f"{code} {c['label']} {code-c['lo']}" for c in cells for code in range(c["lo"],c["hi"])]
    if observation["exit"]!=0 or got!=want:
        raise ValueError("compiled Inputs.at word/mask differs")
    return observation


def ranges(row,data,work,dest,deadline):
    folder,home,plan,cp,argv,binding,prep=data
    cells=intervals(row["example"])
    expected=expected_cells(row["example"])
    guard=plan.claim["assume"]
    interval_cover.check_cover(guard,cells,expected)
    mapping=verify_utf_map(folder,home,cp,work,dest,cells) if row["example"]=="341" else {"selectors":262144}
    exe=work/"jvmcontract"
    shutil.copyfile(checker_source(read(REG)),exe)
    exe.chmod(0o700)
    env=runtime._verifier_env({"home":str(home)})
    binding_key=workflow.canonical_digest(binding)
    leaves=[]
    def inspect(leaf,cell):
        ran=leaf["execution"]
        raw=checked(dest/ran["stdout"],ran["stdoutSha256"])
        if ran["status"]!="exited":
            return "open",ran["status"]
        parsed,ended=checker_output.wire.read(raw.read_text(),"prove",ran["exit"],rows=1)
        if not ended.ok:
            return "open",ended.reason
        return interval_cover.leaf_status(parsed.outcomes[0],ran["exit"],argv[2],plan.claim,cell)
    for i,cell in enumerate(cells):
        left=deadline-time.monotonic()-5
        if left<2:
            break
        seconds=max(1,math.floor(left/(len(cells)-i))-1)
        cmd=argv.copy()
        cmd[0]=str(exe)
        cmd[cmd.index("--assume")+1]=interval_cover.restricted(guard,cell)
        cmd[cmd.index("--timeout")+1]=str(seconds)
        for flag in ("--work","--report"):
            cmd[cmd.index(flag)+1]=f"leaf-{i}/"+flag[2:]
        ran=launch(cmd,work,dest,f"leaf-{i:02}",min(left,seconds+1),env)
        leaf=dict(lo=cell["lo"],hi=cell["hi"],binding=binding_key,execution=ran)
        state,why=inspect(leaf,cell)
        leaf.update(status=state,firstBlocker=why)
        leaves.append(leaf)
        if why and any(token in why.lower() for token in ("a construct it does not implement","unsupported bytecode","no model for","unmodeled","unmodelled","not modeled")):
            break
    return dict(binding=binding,targetPreparationSeconds=prep,selectorObservation=mapping,cells=cells,leaves=leaves,
                observation=interval_cover.qualify(guard,cells,expected,binding_key,leaves,inspect))


def run(arm,row,data,work,dest,deadline):
    if arm=="ranges":
        return ranges(row,data,work,dest,deadline)
    if arm=="mapping":
        from selector_mapping import check
        return check(row,data,work,dest,deadline)
    if arm=="pilots":
        from codec_transition import pilot
        return pilot(row,data,work,dest,deadline)
    if arm=="kernel":
        from model_bridge import prove_model
        return dict(binding=data[5],targetPreparationSeconds=data[6],observation=prove_model(work,dest,data[1],deadline))
    if arm in ("replay","pair-replay"):
        from targets import route, sidecar, interfaces
        folder,home,plan,cp,argv,binding,prep=data
        name="replay-releases" if arm=="pair-replay" else "replay-"+row["side"].replace(".","-")
        example=read(folder/"example.json")
        receipt=route.run(folder,example,sidecar.load(folder,example),name,work/"numbered-replay")
        if isinstance(receipt,interfaces.Unsupported):
            raise ValueError(receipt.describe())
        record=receipt.as_dict()
        if arm=="pair-replay":
            detail=read(folder/receipt.path)["conclusion"]
            if detail["expectation"]!="yes":
                raise ValueError("pair controls did not validate: "+detail["label"])
            record["expectation"]="yes"

        if receipt.execution!="completed":
            details=read(folder/receipt.path)
            raise ValueError("numbered replay: "+str(details.get("conclusion",{}).get("label",receipt.execution)))
        return dict(binding=binding, targetPreparationSeconds=prep, observation=record)
    if arm=="transition":
        from codec_transition import prove
        return prove(row,data,work,dest,deadline)
    from controls import run_controls
    return run_controls(row,data,work,dest,deadline)
