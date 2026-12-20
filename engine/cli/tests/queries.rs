//! Run the client against this exact binary. No installed package or shared library.
use std::process::Command;

#[test]
fn offline_client_checks_both_causes_at_joins_and_replays_a_narrower_plan() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let status = Command::new("python3").args(["-E", "-s", "-B", "../python/check_queries.py",
        env!("CARGO_BIN_EXE_itl")]).status().expect("run Python client");
    assert!(status.success());
}

#[test]
fn a_report_reaches_its_reader_whole_and_ends_quietly_when_the_reader_has_left() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::process::Stdio;
    let temp = tempfile::tempdir().unwrap();
    let (root, state) = (temp.path().join("checkout"), temp.path().join("state"));
    std::fs::create_dir_all(root.join(".git")).unwrap();
    let report = |stdout: Stdio| Command::new(env!("CARGO_BIN_EXE_itl")).env_clear().env("XDG_STATE_HOME", &state)
        .current_dir(&root).arg("inference").stdout(stdout).stderr(Stdio::piped()).output().unwrap();
    let read = report(Stdio::piped());
    assert!(read.status.success() && read.stderr.is_empty(), "{read:?}");
    assert_eq!(String::from_utf8(read.stdout).unwrap().lines().count(), 2);
    // The reader closed its end before the first byte, as head does once it has enough.
    let (reader, writer) = std::io::pipe().unwrap();
    drop(reader);
    let left = report(writer.into());
    assert!(left.status.success() && left.stderr.is_empty(), "{left:?}");
    // The same for every form of impact, through the demo's synthetic history. The demo saves before it
    // says where, so a reader that never listens still gets every file.
    let closed = || { let (reader, writer) = std::io::pipe().unwrap(); drop(reader); Stdio::from(writer) };
    let demo = temp.path().join("demo");
    let itl = |args: &[&str], stdout: Stdio| Command::new(env!("CARGO_BIN_EXE_itl")).env_clear()
        .env("XDG_STATE_HOME", &state).current_dir(temp.path()).args(args).stdout(stdout).stderr(Stdio::piped())
        .output().unwrap();
    let made = itl(&["demo", "demo"], closed());
    assert!(made.status.success() && made.stderr.is_empty(), "{made:?}");
    assert!(demo.join("review.html").exists() && demo.join("request.json").exists());
    let history = demo.join("history");
    let history = history.to_str().unwrap();
    for form in [&["--export"][..], &["--json", "00000000000000000000000000000002"], &["00000000000000000000000000000002"],
                 &["--protect", "0000000000000000000000000000000a", "00000000000000000000000000000002"]] {
        let args = [&["impact", "--offline", history][..], form].concat();
        let whole = itl(&args, Stdio::piped());
        assert!(whole.status.success() && !whole.stdout.is_empty(), "{whole:?}");
        let left = itl(&args, closed());
        assert!(left.status.success() && left.stderr.is_empty(), "{left:?}");
    }
    // An absent reader cannot prevent a requested save, turn a
    // refused overwrite into success or excuse an invalid revision.
    let request = std::fs::read(demo.join("request.json")).unwrap();
    let pin = itl_engine::journal::sha256_hex(&request);
    let spec: serde_json::Value = serde_json::from_slice(&request).unwrap();
    let parent = spec["parent"].as_str().unwrap();
    let prefix = ["impact", "--offline", history, "--at", parent];
    let edit = "00000000000000000000000000000002";
    let goal = "0000000000000000000000000000000a";
    for (form, file) in [
        (&[edit, "--protect", goal, "--prepare"][..], "prepared.json"),
        (&["--request", "demo/request.json", &pin, "--budget", "2", "--html"][..], "out.html"),
    ] {
        let args = [&prefix[..], form, &[file]].concat();
        let made = itl(&args, closed());
        assert!(made.status.success(), "{made:?}");
        let path = temp.path().join(file);
        let saved = std::fs::read(&path).unwrap();
        assert!(!saved.is_empty());
        assert_eq!(itl(&args, closed()).status.code(), Some(2));
        assert_eq!(std::fs::read(&path).unwrap(), saved);
    }
    let invalid = ["inference", "--offline", history, "--at", "missing", "--json"];
    let denied = itl(&invalid, closed());
    assert_eq!(denied.status.code(), Some(2));
    assert!(!denied.stderr.is_empty());
}

#[test]
fn one_binary_supplies_a_matching_client_outside_the_checkout() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::{fs, os::unix::fs::symlink};
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let exe = root.join("itl");
    symlink(env!("CARGO_BIN_EXE_itl"), &exe).unwrap();
    let folder = root.join("my scripts");
    fs::create_dir(&folder).unwrap();
    let module = folder.join("itl.py");
    let export = || Command::new(&exe).env_clear().current_dir(root)
        .args(["python", "my scripts"]).output().unwrap();
    assert!(export().status.success());
    assert_eq!(fs::read(&module).unwrap(), include_bytes!("../../python/itl.py"));
    let share = || Command::new(&exe).env_clear().current_dir(root)
        .args(["python", "--share", "my scripts"]).output().unwrap();
    assert!(share().status.success());
    assert!(!share().status.success());
    assert_eq!(fs::read(folder.join("itl_share.py")).unwrap(), include_bytes!("../../python/itl_share.py"));
    let inference = || Command::new(&exe).env_clear().current_dir(root)
        .args(["python", "--inference", "my scripts"]).output().unwrap();
    assert!(inference().status.success());
    assert!(!inference().status.success());
    assert_eq!(fs::read(folder.join("itl_inference.py")).unwrap(), include_bytes!("../../python/itl_inference.py"));
    let demo = folder.join("check.py");
    fs::write(&demo, r#"from itl import History, Node, Claim
from itl_share import Review, read
from itl_inference import Ledger
h = Ledger()
h.add("document", "source", "fixture")
h.add("memory", "extract", "fixture", mode="derived", links=[("from", "document", "copy")])
with h.native() as engine:
    assert engine.plan(["document"])["refresh"] == ["memory"]
    h.add("decision", "attempt", "fixture", facts={"capture": "complete"},
          links=[("included", "memory", "observed")])
    assert engine.plan(["document"])["stops"] == {"decision":"external"}
    assert engine.plan(["document"], hold=["memory"])["held"] == ["memory"]
    h.add("other", "attempt", "fixture", facts={"capture": "prepared"},
          links=[("uses", "document", "excerpt"), ("available", "memory", "on file")])
    origins = engine.origins("decision", "other")
    assert origins["shared"] == ["document"] and origins["left_only"] == ["memory"]
    assert origins["toward_left"] == {"document":"memory", "memory":"decision"}
    assert origins["toward_right"] == {"document":"other"}
    assert engine.origins("decision", "other", hold=["memory"])["right_only"] == ["document"]
    before = engine.frontier(["other", "decision", "other"])
    assert before["targets"] == ["other", "decision"]
    assert before["inputs"] == {"other":["document"], "decision":["document"]}
    consumers = engine.consumers(iter(["memory", "document", "memory"]))
    assert consumers["sources"] == ["memory", "document"]
    assert consumers["consumers"] == {"memory":["decision"], "document":["decision", "other"]}
    split = engine.via("other", "memory")
    assert not split["reached"] and split["bypass_only"] == ["document"]
    h.add("later", "request", "fixture", links=[("uses","memory","link"), ("uses","other","quote")])
    via = engine.via("later", "memory")
    assert via["reached"] and via["both"] == ["document"]
    assert via["toward_handoff"] == {"document":"memory"}
    assert via["toward_target"] == {"memory":"later", "other":"later", "document":"other"}
    assert engine.via("later", "memory", hold=["other"])["through_only"] == ["document"]
    triples = [("document","memory","later"), ("document","memory","other")]
    paths = engine.bypass(iter(triples))
    assert paths == dict(revision=h.revision, hold=[], comparisons=[
        dict(source="document", handoff="memory", target="later", through=True, bypass=True),
        dict(source="document", handoff="memory", target="other", through=False, bypass=True)])
    routes = engine.bypass(triples, witnesses=True)
    assert routes == dict(paths, comparisons=[
        dict(paths["comparisons"][0], through_path=["document", "memory", "later"],
             through_labels=["copy", "link"], bypass_path=["document", "other", "later"],
             bypass_labels=["excerpt", "quote"]),
        dict(paths["comparisons"][1], through_path=[], through_labels=[],
             bypass_path=["document", "other"], bypass_labels=["excerpt"])])
    assert not engine.bypass(triples[:1], hold=["other"])["comparisons"][0]["bypass"]
    filtered = engine.bypass(triples, exclude_labels=iter(["quote", "third", "quote"]))
    assert filtered["exclude_labels"] == ["quote", "third"] and filtered["unmatched_labels"] == ["third"]
    assert filtered["comparisons"] == [dict(paths["comparisons"][0], bypass=False), paths["comparisons"][1]]
    assert engine.via("later", "memory", exclude_labels=["quote"])["through_only"] == ["document"]
    assert engine.origins("decision", "other", exclude_labels=["excerpt"])["left_only"] == ["document", "memory"]
    summary = engine.handoffs(["decision", "document", "decision"], [(h, t) for _, h, t in triples])
    assert summary == dict(revision=h.revision, hold=[], sources=["decision", "document"], comparisons=[
        dict(handoff="memory", target="later", counts=dict(through_only=0, bypass_only=0, both=1, neither=1),
             examples=dict(both="document", neither="decision")),
        dict(handoff="memory", target="other", counts=dict(through_only=0, bypass_only=1, both=0, neither=1),
             examples=dict(bypass_only="document", neither="decision"))])
    narrowed = engine.handoffs(["document"], [("memory","later")], hold=["document"],
                               exclude_labels=filtered["exclude_labels"])
    assert narrowed["comparisons"][0]["examples"] == {"through_only":"document"}
    assert narrowed["unmatched_labels"] == ["third"]
    # An earlier selection and the full graph are unchanged by the filter.
    assert engine.bypass(triples) == paths
    after = engine.frontier(iter(["later", "other"]), hold=["memory"])
    assert after["revision"] == h.revision != before["revision"]
    assert after["inputs"] == {"later":["memory", "other"], "other":["document"]}
    assert after["stops"] == {"document":"external", "other":"external", "memory":"held"}
    assert before["inputs"] == {"other":["document"], "decision":["document"]}
    h.add("switch", "request", "fixture", links=[("uses","other","first"), ("uses","memory","second"),
          ("references","document","available"), ("uses","other","third")])
    fresh = engine.bypass(triples, exclude_labels=filtered["exclude_labels"])
    assert fresh == dict(filtered, revision=h.revision, unmatched_labels=[])
    assert filtered["unmatched_labels"] == ["third"]
    assert engine.via("switch", "memory", exclude_labels=["third"])["both"] == ["document"]
    assert engine.via("switch", "memory", exclude_labels=["first", "third"])["through_only"] == ["document"]
    witness = engine.bypass([("document","memory","switch")], witnesses=True,
                            hold=["document"], exclude_labels=["first"])
    assert witness["comparisons"][0]["bypass_labels"] == ["excerpt", "third"]
    assert routes["revision"] != witness["revision"]
    prefixes = engine.prefixes(iter([("later","switch"), ("switch","switch")]))
    changes = engine.input_changes(iter(["later","switch"]), ["switch"]*2048+["later"])
    assert changes["pairs"] == 4098
    assert changes["changes"] == {
        "same":dict(pairs=2049,example=["later","later"]),
        "inserted":dict(pairs=2048,example=["later","switch"]),
        "removed":dict(pairs=1,example=["switch","later"])}
    assert prefixes["comparisons"][0]["prefix"] == {"left":2,"right":3,"parents":0,"labeled":0}
    assert prefixes["comparisons"][1]["prefix"] == {"left":3,"right":3,"parents":3,"labeled":3}
    align = engine.align([("later","switch"), ("switch","later")])
    assert align["comparisons"][0]["alignment"] == {"left":["memory","other"],
        "right":["other","memory","other"],"positions":[1,0],"added":[2]}
    assert align["comparisons"][1]["alignment"]["positions"] == [1,0,None]
    affected = engine.consumers(["document", "other"], hold=["memory"])
    assert affected["revision"] == h.revision != consumers["revision"]
    assert affected["consumers"] == {"document":["memory", "other"], "other":["later", "switch"]}
    assert affected["stops"] == {"memory":"held", "other":"external", "later":"external", "switch":"external"}
    assert engine.consumers(["memory"])["consumers"]["memory"] == ["decision", "later", "switch"]
    assert consumers["consumers"]["memory"] == ["decision"]
import json, subprocess
with open("history", "xb") as out:
    h.write(out)
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--frontier", "later", "other", "--hold", "memory"])
assert json.loads(reply) == dict(after,revision=h.revision)
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--consumers", "document", "other", "--hold", "memory"])
assert json.loads(reply) == affected
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--bypass", *triples[0], "--bypass", *triples[1], "--hold", "document"])
assert paths["revision"] != h.revision
assert json.loads(reply) == dict(paths,revision=h.revision,hold=["document"])
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--bypass", *triples[0], "--bypass", *triples[1],
                                "--exclude-label", "quote", "--exclude-label", "third"])
assert json.loads(reply) == fresh
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--bypass", "document", "memory", "switch", "--witnesses",
                                "--exclude-label", "first", "--hold", "document"])
assert json.loads(reply) == witness
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--align", "later", "switch", "--align", "switch", "later"])
assert json.loads(reply) == align
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "history", "--pin", h.revision,
                                "--prefixes", "later", "switch", "--prefixes", "switch", "switch"])
assert json.loads(reply) == prefixes
with h.history(["decision"]) as graph:
    assert graph.fork(["document"]).verify().status("decision") == "reopened"
with h.native() as engine:
    old = engine.input_diffs([("later","switch")]*4097)
    assert old["changes"] == {"inserted":dict(pairs=4097,example=["later","switch"])}
    sources = ["other", "document", "other"]
    targets = ["decision", "switch", "switch"]
    direct = engine.occurrences(iter(sources), iter(targets))
    assert direct == dict(revision=h.revision, sources=["other", "document"], targets=["decision", "switch"],
        counts=dict(other=2, document=0), unknown={},
        occurrences=dict(decision=[], switch=[dict(id="other", position=0, label="first"),
                                              dict(id="other", position=2, label="third")]))
    h.add("excerpt","request","fixture",links=[("uses","memory","choice"), ("uses","other","quote")])
    h.add("lost","request","fixture",mode="gap",gaps=dict(input="deleted"))
    assert engine.occurrences(sources, targets) == dict(direct, revision=h.revision)
    targets.extend(["lost", "excerpt"])
    observed = engine.occurrences(sources, targets)
    assert observed["unknown"] == {"lost":"gap"} and observed["occurrences"]["lost"] is None
    assert observed["counts"] == {"other":3, "document":0} and direct["counts"]["other"] == 2
    totals = engine.occurrences(sources, targets, counts=True)
    assert totals == {k:v for k,v in observed.items() if k != "occurrences"}
    diffs = engine.input_diffs(iter([("later","excerpt"), ("lost","excerpt")]))
    assert diffs["changes"] == {"relabeled":dict(pairs=1,example=["later","excerpt"]),
                                "unknown":dict(pairs=1,example=["lost","excerpt"])}
    assert diffs["comparisons"][0] == dict(targets=["later","excerpt"], diff=dict(
        change="relabeled",prefix=0,suffix=1,
        left=dict(width=1,first=dict(id="memory",label="link")),
        right=dict(width=1,first=dict(id="memory",label="choice"))))
    assert diffs["comparisons"][1]["diff"] is None
    assert engine.input_diffs([("later","switch")]*4097) == dict(old, revision=h.revision)
    def stream():
        for _ in range(4096):
            yield "later","switch"
        yield "lost","excerpt"
        yield "switch","later"
        yield "later","switch"
    assert engine.input_diffs(stream(), counts=True) == dict(revision=h.revision, pairs=4099, changes={
        "inserted":dict(pairs=4097,example=["later","switch"]),
        "unknown":dict(pairs=1,example=["lost","excerpt"]),
        "removed":dict(pairs=1,example=["switch","later"])})
with open("extended", "xb") as out:
    h.write(out)
occurrences = ["python3", "my scripts/itl_inference.py", "extended", "--pin", h.revision,
               "--occurrences", json.dumps(sources), json.dumps(targets)]
assert json.loads(subprocess.check_output(occurrences)) == observed
assert json.loads(subprocess.check_output(occurrences + ["--counts"])) == totals
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "extended", "--pin", h.revision,
                                "--input-diff", "later", "excerpt", "--input-diff", "lost", "excerpt"])
assert json.loads(reply) == diffs
reply = subprocess.check_output(["python3", "my scripts/itl_inference.py", "extended", "--pin", h.revision,
                                "--input-diff", "later", "excerpt", "--input-diff", "lost", "excerpt", "--counts"])
assert json.loads(reply) == {k:v for k,v in diffs.items() if k != "comparisons"}
with History([Node("test"), Node("prompt")],
             [Claim("finding", ["test"], ["prompt"])], revision="local") as h:
    change = h.fork(["prompt"]).verify()
    assert h.check(change.receipt(), expected=change.question).status("finding") == "reopened"
    assert change.reusable("finding") == ("test",)
    review = Review(change, protect=["finding"])
    with read(review.export(reveal=["prompt"]), expected=review.pin) as peer:
        assert peer.impact.incomplete_claims == {"c0"}
"#).unwrap();
    let run = Command::new("python3").env_clear().current_dir(root)
        .env("PATH", std::env::join_paths([root, std::path::Path::new("/usr/bin")]).unwrap())
        .args(["-E", "-s", "-B"]).arg(&demo).output().unwrap();
    assert!(run.status.success(), "{run:?}");
    fs::write(&module, b"my script").unwrap();
    assert!(!export().status.success());
    assert_eq!(fs::read(&module).unwrap(), b"my script");
    fs::remove_file(&module).unwrap();
    symlink(root.join("missing"), &module).unwrap();
    assert!(!export().status.success());
    assert!(!root.join("missing").exists());
}
