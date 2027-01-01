//! Pair events through the ordinary shared journal. No private files or
//! current roster values exist, even for the completed reviews.
use super::*;

pub const WORKER: &str = "private-worker";
pub const REVIEWER: &str = "private-reviewer";

fn digest(value: Value) -> String { itl_engine::journal::sha256_hex(value.to_string().as_bytes()) }

pub struct Pair<'a> {
    pub m: &'a Machine,
    pub repo: PathBuf,
    pub base: String,
    pub worker: String,
    pub reviewer: String,
}

pub struct Suggestion<'a> {
    pub id: String,
    pub boundary: String,
    pub offer: String,
    sender: &'a str,
    recipient: &'a str,
    who: &'a str,
    topic: &'a str,
}

impl<'a> Pair<'a> {
    pub fn new(m: &'a Machine) -> Self {
        let repo = m.repository("project");
        let base = m.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned();
        m.read(&repo, &["work", "init"]);
        fs::create_dir_all(repo.join(".itl/events")).unwrap();
        fs::write(repo.join(".itl/events/pairs.toml"), include_str!("../../../../../.itl/events/pairs.toml")).unwrap();
        m.read(&repo, &["work", "kinds", "update", "--by", "person"]);
        let mut pair = Self { m, repo, base, worker:String::new(), reviewer:String::new() };
        pair.worker = pair.join("Maker", "worker", WORKER, "day-1");
        pair.reviewer = pair.join("Checker", "reviewer", REVIEWER, "day-1");
        pair
    }

    pub fn join(&self, seat: &str, role: &str, who: &str, round: &str) -> String {
        let data = json!({"seat":seat,"team":"test","round":round,"role":role});
        let id = digest(json!(["assignment",seat,"test",round]));
        self.emit(who, "PairAssigned", &id, &[], data);
        id
    }

    pub fn emit(&self, who: &str, kind: &str, id: &str, inputs: &[&str], data: Value) {
        let actor = json!({"kind":"agent","client":"codex","id":who,"known":"session"});
        let request = json!({"id":format!("tell-{id}"),"by":actor,"changes":[{"record":{
            "kind":kind,"version":1,"actor":actor,"id":id,"item":format!("pairs/{id}"),"inputs":inputs,"data":data}}]});
        let mut child = self.m.command(&self.repo, "itl").args(["work","apply"])
            .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
        serde_json::to_writer(child.stdin.take().unwrap(), &request).unwrap();
        good(child.wait_with_output().unwrap());
    }

    pub fn member(&self, who: &str) -> &str {
        match who { WORKER => &self.worker, REVIEWER => &self.reviewer, _ => panic!("unknown fixture session") }
    }

    pub fn status(&self, who: &str, state: &str, phase: &str, base: &str, head: &str) -> String {
        self.report(who, self.member(who), state, phase, base, head)
    }

    pub fn report(&self, who: &str, member: &str, state: &str, phase: &str, base: &str, head: &str) -> String {
        let hash = digest(json!([member,state,phase,base,head]));
        let id = &hash[..32];
        self.emit(who, "PairHandoff", id, &[member], json!({
            "member":member,"phase":phase,"revision":head,"base":base,"state":state,
            "digest":hash,"report":{"in":"pairs","id":hash}}));
        id.to_owned()
    }

    pub fn suggest<'b>(&'b self, from: &str, (recipient, who): (&'b str, &'b str), topic: &'b str,
                       subject: &str, earliest: &str) -> Suggestion<'b> {
        let sender = self.member(from);
        let hash = digest(json!(topic));
        let data = json!({"sender":sender,"recipient":recipient,"topic":topic,"earliest":earliest,
            "revision":subject,"digest":hash,"note":{"in":"pairs","id":hash}});
        let id = digest(json!(["advice",data]));
        self.emit(from, "PairAdvice", &id, &[recipient, sender], data);
        let boundary = digest(json!(["boundary",recipient,topic]));
        Suggestion { offer: format!("offer-{id}"), id, boundary, sender, recipient, who, topic }
    }

    pub fn offer(&self, s: &Suggestion, point: &str) {
        self.emit(s.who, "PairBoundary", &s.boundary, &[s.recipient], json!({"member":s.recipient,"point":point}));
        self.emit(s.who, "PairOffer", &s.offer, &[&s.id,&s.boundary],
            json!({"member":s.recipient,"advice":s.id,"boundary":s.boundary}));
    }

    pub fn answer(&self, s: &Suggestion, revision: &str, decision: &str) {
        self.emit(s.who, "PairDecision", &format!("decision-{}",s.id), &[&s.offer], json!({
            "sender":s.sender,"recipient":s.recipient,"advice":s.id,"topic":s.topic,"decision":decision,"revision":revision
        }));
    }

    pub fn decision(&self, topic: &str, subject: &str, revision: &str, decision: &str, release: bool) -> String {
        let s = self.suggest(REVIEWER, (&self.worker, WORKER), topic, subject, "checkpoint");
        if release {
            self.offer(&s, "checkpoint");
            self.answer(&s, revision, decision);
        }
        s.id
    }

    pub fn commit(&self, parents: &[&str], text: &str) -> String {
        let mut args = vec!["-c","user.name=A","-c","user.email=a@example.invalid","commit-tree","HEAD^{tree}","-m",text];
        for parent in parents { args.extend(["-p",parent]); }
        self.m.git(&self.repo, &args).trim().to_owned()
    }

    pub fn why(&self, commit: &str) -> Value { self.m.json(&self.repo, &["why",commit,"--json=v2"]) }
    pub fn text(&self, commit: &str) -> String { self.m.read(&self.repo, &["why",commit,"--collaboration"]) }
}
