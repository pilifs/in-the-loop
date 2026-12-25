//! A synthetic worker host executes one Git command and reports one job
//! submission. No provider, job queue or saved client history is involved.
use super::*;

const HOST: &str = r#"
import hashlib, json, os, subprocess, sys, uuid
client = sys.argv[1]
via = {'opencode':'http', 'pi':'rpc'}[client]
cli, launch, head = (os.environ['ITL_EVENT_' + key] for key in ('CLI', 'INVOCATION', 'START'))
session, thread = str(uuid.uuid4()), str(uuid.uuid4())
attempt, request = uuid.uuid4().hex, uuid.uuid4().hex
job = 'fixture-' + client

def encode(value):
    return json.dumps(value, separators=(',', ':'))

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def identity(source, key):
    return digest('itl-event/v1\0' + source + '\0' + key)[:32]

def append(*rows):
    raw = subprocess.check_output([cli, 'events', 'append', '--launch', launch, head], input=encode(rows).encode())
    assert json.loads(raw)['added'] == [identity(row['source'], row['key']) for row in rows]

def observe(suffix, kind, inputs, **data):
    key, source = attempt + '/' + suffix, 'agent-client/' + client
    append(dict(source=source, key=key, kind=kind, version=1, inputs=inputs, data=dict(attempt=attempt, **data)))
    return identity(source, key)

prompt, call = digest('fixture prompt'), digest('worker call')
selection = observe('selection', 'ContextSelected', [launch], session=session, invocation=launch,
                    model='fixture/local', effort='low', number=1, promptSha256=prompt, resume=None, run=None, phase=None)
delivery = observe(via, 'ContextSupplied', [selection], via=via, promptSha256=prompt)
binding = observe('binding', 'ThreadBound', [delivery], thread=thread)
start = observe('1', 'ToolStarted', [binding], tool='command_execution', position=1, workerCall=call)
os.environ["ITL_EVENT_INPUT"] = start
pointer = json.loads(subprocess.check_output([cli, 'events', 'origin']))
assert pointer['basis'] == 'worker-start' and pointer['call'] == start
subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '--allow-empty', '-q', '-m', 'private-fixture'], check=True,
               env=dict(os.environ, ITL_EVENT_INPUT=start))
source, work = 'jobs/direct', digest('work')
append(dict(source=source, key=request, kind='JobSubmitted', version=1, inputs=[launch, start],
            data=dict(request=request, attempt=request, run=None, job=job, work=work, needs=[], supersedes=None)),
       dict(source=source, key=request+'/result', kind='JobResolved', version=1, inputs=[identity(source, request)],
            data=dict(returned=dict(job=job, work=work), file_action='write', spec=digest('spec'))))
# A real batch result and a reuse have their own attempts and row IDs.
source, batch, manifest = 'jobs/batch', uuid.uuid4().hex, digest('manifest')
prior = 'job-attempts/batch'
append(dict(source=prior, key=batch, kind='BatchSubmissionAttempted', version=1, inputs=[launch,start],
            data=dict(attempt=batch,batch='test',manifest=manifest,rows=2)))
def outcome(row, action):
    spec = dict(job='job-'+row,work=work)
    return dict(source=source,key=batch+'/'+row,kind='JobResolved',version=1,inputs=[identity(source,batch)],
                data=dict(batch='test',row=row,requested=spec,returned=spec,spec_sha256=digest(row),
                          file_action=action,did='written' if action=='write' else 'there'))
append(dict(source=source,key=batch,kind='BatchSubmitted',version=1,inputs=[identity(prior,batch),launch,start],
            data=dict(request=batch,attempt=batch,batch='test',manifest=manifest)),outcome('one','write'),outcome('two','reuse'))

# Citing a selection, borrowing an unrelated return or dropping the guard
# cannot produce a worker action receipt even under this same invocation.
def negative(label, inputs, guarded=True, returned=None):
    source, key = 'jobs/direct', uuid.uuid4().hex
    rows = [dict(source=source,key=key,kind='JobSubmitted',version=1,inputs=inputs,
                 data=dict(request=key,attempt=key,job=label,work=work)),
            dict(source=source,key=key+'/result',kind='JobResolved',version=1,inputs=[identity(source,key)],
                 data=dict(returned=dict(job=returned or label,work=work),file_action='write',spec=digest('spec')))]
    if guarded:
        append(*rows)
    else:
        subprocess.check_output([cli,'events','append'],input=encode(rows).encode())
negative('context',[launch,selection])
negative('foreign',[launch,start],returned='different')
negative('declaration',[launch,start],guarded=False)
for target, field in [((), 'maker'), (('--job', job), 'submitter')]:
    report = json.loads(subprocess.check_output([cli, 'why', *target, '--json=v2']))
    assert report['coverage'][field] == 'not on record', report['coverage']

finish = observe('2', 'ToolFinished', [binding, start], tool='command_execution', position=2, status='completed', exit=0)
counts = dict(input_tokens=None, output_tokens=None, cache_read_input_tokens=None, cache_creation_input_tokens=None,
              reasoning_output_tokens=None)
usage = dict(steps=0, incomplete_steps=0, steps_without_usage=0, known_usage=counts,
             reported_cost_usd=None, provider_cost_usd=None, **counts)
turn = digest(encode(['worker turn', session, str(uuid.UUID(hex=attempt))]))
body = ''.join(encode(row) + '\n' for row in [
    dict(type='turn_start', operation='prompt', turn=turn, usage=usage),
    dict(type='tool_start', call=1),
    dict(type='tool_end', call=1, status='completed', exit=0),
    dict(type='turn_end', phase='settled')])
checkpoint = digest('settled')
header = dict(type='itl-offline-stream', version=1, client=client, turns=1, sha256=digest(body), checkpoint=checkpoint)
stream = encode(header) + '\n' + body
tool = dict(call=call, running=digest('running'), start=start, finish=finish)
link = dict(client=client, attempt=attempt, checkpoint=checkpoint, stream=stream, tools=[tool])
cmd = [cli, 'events', 'worker-checkpoint']
for bad in [dict(link,checkpoint=tool['running']),dict(link,attempt=uuid.uuid4().hex),
            dict(link,tools=[dict(tool,finish=start)]),dict(link,tools=[dict(tool,call=digest('wrong'))])]:
    assert subprocess.run(cmd, input=encode(bad).encode(), capture_output=True).returncode != 0
negative('too-late',[launch,start])
subprocess.check_output(cmd, input=encode(link).encode())

source = client + '-stream'
print(encode(dict(launch=launch, attempt=attempt, checkpoint=checkpoint, stream=stream, job=job, pointer=pointer,
                  turn=identity(source, launch), call=identity(source, launch+'/3'), finish=identity(source, launch+'/4'))))
"#;

pub(super) fn run(m: Machine, client: &str, altered: bool) {
    let repo = m.repository("worker");
    git_opt::prepare(&repo);
    m.read(&repo, &["agents", "git", "on"]);
    let host = m.path("worker.py");
    fs::write(&host, HOST).unwrap();
    let output = good(m.command(&repo, "itl").env("TMPDIR", m.path(""))
        .args(["run", "--events", "--", "python3"]).arg(host).arg(client).output().unwrap());
    let observed: Value = serde_json::from_str(&output).unwrap();
    let commit = m.git(&repo, &["rev-parse", "HEAD"]);
    let job = observed["job"].as_str().unwrap();
    let why = |target: &[&str]| m.json(&repo, &[&["why"][..], target, &["--json=v2"]].concat());
    let (candidate, _) = writer(&m, &repo)(1, "offline", &observed["pointer"], commit.trim());
    assert_eq!(why(&[&candidate])["origins"], json!([]));
    let before = why(&[commit.trim()]);
    assert_eq!(before["coverage"]["maker"], "not on record");
    assert_eq!(why(&["--job", job])["coverage"]["submitter"], "not on record");

    // Only importing the exact checkpoint can connect either action to a turn.
    let mut child = m.command(&repo, "itl")
        .args(["events", &format!("import-{client}"), observed["launch"].as_str().unwrap(), "--checkpoints"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut stream = observed["stream"].as_str().unwrap().to_owned();
    if altered {
        // An equally well-formed declaration with identical usage, commands,
        // turn handle and outcome, but for a different worker checkpoint.
        stream = stream.replace(observed["checkpoint"].as_str().unwrap(), &"b".repeat(64));
    }
    child.stdin.take().unwrap().write_all(stream.as_bytes()).unwrap();
    good(child.wait_with_output().unwrap());
    if altered {
        assert_eq!(why(&[commit.trim()])["coverage"]["maker"], "not on record");
        assert_eq!(why(&[&candidate])["coverage"]["maker"], "not on record");
        assert_eq!(why(&["--job", job])["coverage"]["submitter"], "not on record");
        return;
    }
    let made = why(&[commit.trim()]);
    let submitted = why(&["--job", job]);
    let prepared = why(&[&candidate]);
    assert_eq!(prepared["origins"][0]["receipt"]["caller"], made["origins"][0]["receipt"]["caller"]);
    assert_eq!(m.json(&repo,&["why",&candidate,"--origins","--json"])["origins"],json!([]));
    assert_eq!(m.json(&repo, &["why", &candidate, "--tools", "--json=v2"])["origins"][0]["tools"][0]["finish"],observed["finish"]);
    for (id, action) in [("job-one", "write"), ("job-two", "reuse")] {
        let row = why(&["--job", id]);
        assert_eq!(row["submissions"][0]["action"],action,"{row}");
        assert_eq!(row["submissions"][0]["caller"],submitted["submissions"][0]["caller"]);
    }
    for id in ["context","foreign","different","declaration","too-late"] {
        assert!(m.read(&repo, &["why","--job",id]).contains("not on record"));
    }
    assert!(m.read(&repo,&["why","--job",job]).contains("checkpoint"));
    assert!(m.read(&repo,&["why",&candidate,"--collaboration"]).contains("checkpoint"));
    assert_eq!(made["coverage"]["maker"], "recorded", "{made}");
    assert_eq!(submitted["coverage"]["submitter"], "recorded", "{submitted}");
    for caller in [&made["origins"][0]["receipt"]["caller"], &submitted["submissions"][0]["caller"]] {
        assert_eq!(caller["client"], client);
        for field in ["launch", "attempt", "checkpoint", "turn", "call", "finish"] {
            assert_eq!(caller[field], observed[field], "{field}");
        }
    }
    let linked = m.path("sibling");
    m.git(&repo, &["worktree","add","-q","--detach",linked.to_str().unwrap()]);
    assert_eq!(m.json(&linked,&["why","--job",job,"--json=v2"]), submitted);
    assert_eq!(m.json(&linked,&["why",commit.trim(),"--json=v2"]), made);
    let saved = m.path("answer.json");
    for (target, report) in [(&[commit.trim()][..], before), (&[commit.trim()][..], made), (&["--job", job][..], submitted)] {
        fs::write(&saved, report.to_string()).unwrap();
        let args = [&["why"][..], target, &["--as-of", saved.to_str().unwrap()]].concat();
        assert_eq!(m.json(&repo, &args), report);
    }
}
