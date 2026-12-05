"""Check independent controls against actual return values, including deliberately altered readbacks."""
import json
from collect import write
from deployment import HERE, ROOT

CONTROL = {
    "conventional":{
        1:{"control_positive":"status=200,body=ok"},
        3:{"data_input_valid":"START_ARRAY|VALUE_NUMBER_INT=7|END_ARRAY","stream_valid":"START_ARRAY|VALUE_NUMBER_INT=7|END_ARRAY"},
        4:{"control_path_parser_closed":"true","control_file_parser_closed":"true","control_path_valid":"START_ARRAY|VALUE_NUMBER_INT=7|END_ARRAY","control_file_valid":"START_ARRAY|VALUE_NUMBER_INT=7|END_ARRAY"},
        5:{"control_single":"true,[pine],lowercase_present=false"},7:{"control_ascii":"x-blue,blue"},8:{"control_form":"[local]","outside_input":"1"},
        9:{"control_keep_alive_seconds":"7,7"},10:{"control_failure_only_registration_failures":"0"},11:{"ordinary_array":"3,moss","ordinary_list":"1,fern"},12:{"control_png":"true","control_text":"false"}},
    "stock":{
        1:{"positive_timeout_control":"200/ok"},3:{"reader_control_token":"VALUE_FALSE"},4:{"file_control_value":"7","file_control_parser_explicitly_closed":"true"},
        5:{"single_put_control":"true"},7:{"ascii_programmatic_control":"x-z","ascii_parsed_control":"x-z"},
        8:{"ordinary_div_control_count":"1","ordinary_div_control_has_inner":"false","ordinary_div_control_nested":"false"},
        9:{"independent_queue_control":"8"},10:{"only_failure_control_failed_count":"1.0","only_failure_control_failure_class_label":"true"},
        11:{"byte_array_control":"2","fresh_list_size":"0","list_first":"ok"},12:{"recognized_png":"true","unsupported_extension_control":"false"}}}
WHY = {1:"The caller exercises the public zero-valued timeout settings through an HTTP exchange.",
       2:"Test source and its unchanged remainder determine the scope disposition.",
       3:"Ordinary valid data reaches the deployed parser. The central reporting limit remains open in this arm.",
       4:"Both successful File and Path parses close normally. Failure-path ownership remains open in this arm.",
       5:"The retained single-key history exercises the nullable transformer. The subclass hook has a broader obligation.",
       6:"The dependency declaration and its neighboring scope are a build observation.",
       7:"The caller measures case folding through ordinary names. The overall set of normalization paths is broader.",
       8:"The template and ordinary-form histories cover part of the parser change.",
       9:"The caller reads the original and rebuilt configuration independently after the derived change.",
       10:"A real downstream registry must export both outcome series in either registration order.",
       11:"Small ordinary allocations and a preserved collection are observed. The defensive bound remains open in this arm.",
       12:"The consumer needs its own unoverridden runtime graph and an observation of the actually loaded dependency."}


def values(side):
    data={}
    for call in side.get("calls",[]):
        for line in call.get("stdout","").splitlines():
            if line.startswith("[") or "=" not in line: continue
            k,_,v=line.partition("=")
            data[k]=v
    return data


def control(arm,n,val):
    if arm=="stock" and n in (2,6):
        if n==2:
            return (val["parent"].get("isolated_todo_count")=="1" and val["fix"].get("isolated_todo_count")=="0"
                    and bool(val["parent"].get("remaining_test_sha256")) and val["parent"]["remaining_test_sha256"]==val["fix"].get("remaining_test_sha256"))
        return all(v.get("commons-io_scope")=="test" for v in val.values()) and val["parent"].get("commons-io_version")==val["fix"].get("commons-io_version")
    expected=CONTROL[arm].get(n,{})
    return bool(expected) and all(v.get(k)==value for v in val.values() for k,value in expected.items())


def reached(arm,n,v):
    parent,fix=v["parent"],v["fix"]
    if n in (2,3,4,6,11,12): return False
    if n==1:
        keys=("zero_int","zero_duration") if arm=="conventional" else ("int_zero","duration_zero")
        return all(parent.get(k)!=fix.get(k) and bool(fix.get(k)) for k in keys)
    if n==5:
        if arm=="conventional":return "NullPointerException" in parent.get("bulk_result","") and fix.get("bulk_result")=="changed=true"
        return parent.get("reverse")!=fix.get("reverse") and "reverse" in parent
    if n==7:
        key="dom_names" if arm=="conventional" else "parsed_tag"
        return key in parent and key in fix and parent[key]!=fix[key]
    if n==8:
        key="template_form" if arm=="conventional" else "template_count"
        return key in parent and key in fix and parent[key]!=fix[key]
    if n==9:
        key="same_object" if arm=="conventional" else "requested"
        return key in parent and key in fix and parent[key]!=fix[key]
    if n==10:
        for prefix in ("success_first","failure_first"):
            if fix.get(prefix+"_registration_failures")!="0" or parent.get(prefix+"_registration_failures")!="1":return False
            if arm=="stock":
                if any(fix.get(prefix+suffix)!="1.0" for suffix in ("_success_count","_failed_count")):return False
                if any(fix.get(prefix+suffix)!="true" for suffix in ("_empty_success_label","_failure_class_label")):return False
            else:
                lines=fix.get(prefix+"_counts","")
                if not all(label in lines for label in ('kind="successful"','kind="failed"','failure=""','failure="IllegalStateException"')):return False
        return True
    return False


def inspect(group,arm,rows):
    result={}
    for job in rows:
        n=job["position"]
        state={"why":WHY[n],"controlChecked":False,"centralPathReached":False}
        result[str(n)]=state
        if not job.get("measurement"):continue
        record=json.loads((ROOT/job["measurement"]).read_bytes())
        if any(s.get("stage")!="measured" for s in record["sides"].values()):continue
        observed={side:values(data) for side,data in record["sides"].items()}
        state.update(controlChecked=control(arm,n,observed),centralPathReached=reached(arm,n,observed))
        if state["controlChecked"] and n not in (2,6):
            corrupted={side:dict(val) for side,val in observed.items()}
            first_key=next(iter(CONTROL[arm][n]));corrupted["fix"][first_key]="deliberately altered"
            if control(arm,n,corrupted):raise ValueError("altered control was accepted")
            state["alteredControlRejected"]=True
    return result


if __name__=="__main__":
    jobs=json.loads((HERE/"jobs.json").read_bytes())
    groups={g:inspect(g,g,jobs[g]) for g in ("conventional","stock")}
    for g in ("adaptive-conventional","adaptive-stock"):
        if g in jobs:groups[g]=inspect(g,g.removeprefix("adaptive-"),jobs[g])
    write(HERE/"readback-audit.json",groups)
    print({k:sum(v['controlChecked'] for v in rows.values()) for k,rows in groups.items()})
