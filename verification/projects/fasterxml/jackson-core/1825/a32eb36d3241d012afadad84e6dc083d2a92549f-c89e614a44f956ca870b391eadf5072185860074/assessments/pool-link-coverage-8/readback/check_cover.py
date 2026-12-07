"""Re-encode the two sealed reachable covers from their collected private frames with independent global equations."""
from collections import Counter, deque
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("llm-dlc/tools", "lib/python", "examples/tools")]
from project_evidence import digest, load, write
from project_frame_transfer import permission_graph, require
from project_permission_history import frame_cover, check_counts
from slot_permission import ACTIONS, State as Permission


IDLE = ("idle",0)
EMPTY = (0,0,0,0)


def check(result, raw, model):
    frame_cover(result, raw)
    check_counts(result)
    wave_mode = result["claim"] == "q18"
    stacks = {tuple(k):fs for k,fs in raw["frames"]}
    table = {(tuple(k),cell,chosen):(tuple(f),slot,kind,word)
             for (k,cell,chosen),(f,slot,kind,word) in raw["moves"]}
    # Recover pending and inside flags from the actual active and suspended JVM frames.
    local = {IDLE:(0,False)}
    for key, fs in stacks.items():
        method, pc, variables, operands = fs[0]
        pending, inside = 0, False
        if method == "r":
            if pc == 15:
                pending = operands[-1] or 0
            elif 16 <= pc < 27:
                pending = variables[1] or 0
            elif len(fs) > 1:
                bridge = fs[1]
                if len(fs) == 3 or bridge[1] < 8:
                    pending = bridge[2][0]
                    inside = len(fs) == 3
        local[key] = pending, inside

    def project(s):
        left,right,slot,chosen,count,_ = s
        a,entered = local[left]
        b,inside = local[right]
        return Permission(slot,a,b,entered,inside,chosen,count)
    def outgoing(s):
        left,right,cell,chosen,count,wave = s
        p,owed,finished,hits = wave
        for actor, key in enumerate((left,right)):
            bit = 1 << actor
            if key == IDLE:
                choices = {}
                if not wave_mode or not p:
                    for word, c in enumerate(("A","B"),1):
                        choices[c] = (("l0",word),cell,"begin-link",word)
                if not wave_mode or (owed > 0 and bit & owed):
                    choices["release"] = (("r0",0),cell,"begin-release",0)
            else:
                choices = {"step":table[key,cell,False]}
                if key[0] == "l18" and cell == 0 and not chosen:
                    choices["select"] = table[key,cell,True]
            for choice,(frame,slot,kind,word) in sorted(choices.items()):
                if kind in ("reject","install"):
                    action = ("select link " if choice == "select" else "link ") + "AB"[word-1]
                else:
                    action = {"exchange":"exchange","entry":"enter callback","leaf-return":"return"}.get(kind)
                actions = [8*actor + ACTIONS.index(action)] if action else []
                fs = (frame,right) if actor == 0 else (left,frame)
                next_wave = wave
                if wave_mode:
                    if kind == "begin-link":
                        require(fs[1-actor] == IDLE and cell == 0 and wave == EMPTY, "early new wave")
                        next_wave = word,-1,0,0
                    elif kind == "link-exit":
                        require(p == word == abs(slot) and owed == -1, "wave did not start with a completed installation")
                        next_wave = p,3,0,0
                    elif kind == "begin-release":
                        next_wave = p,owed ^ bit,finished,hits
                    elif kind == "entry":
                        require(abs(word) == p and not hits, "wrong pool or second entry")
                        next_wave = p,owed,finished,1
                    elif kind == "release-exit":
                        require(not (owed & bit or finished & bit), "release did not run exactly once")
                        if finished == (3 ^ bit):
                            require(fs == (IDLE,IDLE) and slot == owed == 0 and hits == 1,
                                    "incomplete or empty delivery on a completed wave")
                            next_wave = EMPTY
                        else:
                            next_wave = p,owed,finished | bit,hits
                target = (*fs,slot,chosen or choice == "select",count + int(kind == "entry" and word < 0),next_wave)
                yield actor,choice,target,actions,kind,word

    root = (IDLE,IDLE,0,False,0,EMPTY)
    require(project(root) == Permission(), "initial projection differs")
    ids, todo = {root:0}, deque([root])
    h = sha256()
    model_states, model_edges = {Permission()}, set()
    edge_count = visible = 0
    events, action_counts = Counter(), Counter()
    while todo:
        s = todo.popleft()
        begin = project(s)
        record = []
        for actor,choice,t,actions,kind,word in outgoing(s):
            if t not in ids:
                ids[t] = len(ids)
                todo.append(t)
            end = project(t)
            require(end.conserved(), "permission was lost or duplicated")
            if actions:
                a, = actions
                source = begin.number()
                require(model[source,a] == end, "different actor-labelled permission successor")
                model_states.add(end)
                model_edges.add((source,a,end.number()))
                action_counts[ACTIONS[a % 8]] += 1
                visible += 1
            else:
                require(begin == end, "private instruction changed an observation")
            events[kind] += 1
            edge_count += 1
            record.append([actor,choice,ids[t],actions,kind,word])
        require(bool(record), "dead end")
        h.update(json.dumps([s,record],separators=(",",":")).encode()+b"\n")
    counts = {"concreteStates":len(ids),"concreteEdges":edge_count,"terminalStates":0,
              "privateEdges":edge_count-visible,"visibleEdges":visible,"modelStepsByAction":dict(action_counts),
              "distinctModelStates":len(model_states),"distinctModelEdges":len(model_edges)}
    require(counts == result["coverage"] and events == result["events"] and h.hexdigest() == result["reachableSha256"],
            "complete cover, observations or breadth-first graph digest differ")
    return {"coverage":counts, "reachableSha256":h.hexdigest()}


def main():
    registration = load(CASE / "readback/question.json")
    def read(ref):
        data = (ROOT / ref["path"]).read_bytes()
        require(digest(data) == ref["sha256"], "registered input changed: " + ref["path"])
        return data
    require(digest(Path(__file__).read_bytes()) == registration["checkerSha256"], "different readback code")
    for ref in registration["support"]:
        read(ref)
    primary = gzip.decompress(read(registration["originalReceipt"]))
    original = json.loads(primary)
    require(digest(primary) == registration["originalReceiptSha256"] and original["id"] == registration["originalJob"]
            and original["sourceCommit"] == registration["originalSource"] and original["status"] == "passed",
            "different original collector")
    inventory = {r["path"]:r["sha256"] for r in original["outputs"]}
    model_info = json.loads(read(registration["permissionModel"]))
    sealed = gzip.decompress((ROOT/model_info["archivedReceipt"]).read_bytes())
    require(digest(sealed) == model_info["receiptSha256"] and json.loads(sealed)["status"] == "passed",
            "different original abstract proof receipt")
    files = {Path(name).name:{"path":name,"sha256":h} for name,h in model_info["outputs"].items()}
    model = permission_graph(read(files["states.txt"]).decode(), json.loads(read(files["result.json"]))["exploration"]["successorCover"])
    both = {}
    for ident, refs in registration["claims"].items():
        require(all(inventory[ref["path"]] == ref["sha256"] for ref in refs.values()),
                "private frames or original result not collected by the primary job")
        packet = json.loads(read(refs["result"]))
        require(packet["claim"] == ident and packet["job"] == registration["originalJob"]
                and packet["outputs"][ident+"-frames.json.gz"] == refs["frames"]["sha256"], "different original inputs")
        both[ident] = check(packet, json.loads(gzip.decompress(read(refs["frames"]))), model)
    output = CASE / "runs" / os.environ["VERIFY_JOB_ID"] / "certified-covers.json"
    write(output, {"schema":"public-history-cover-readback/v1","job":os.environ["VERIFY_JOB_ID"],
                   "sourceCommit":os.environ["VERIFY_SOURCE_COMMIT"],"originalJob":registration["originalJob"],
                   "originalReceiptSha256":registration["originalReceiptSha256"], "claims":both,
                   "registrationSha256":digest((CASE/"readback/question.json").read_bytes())})
    print({key:(row["coverage"]["concreteStates"],row["coverage"]["concreteEdges"]) for key,row in both.items()})


if __name__ == "__main__":
    main()
