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

impl<'a> Pair<'a> {
    pub fn new(m: &'a Machine) -> Self {
        let repo = m.repository("project");
        let base = m.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned();
        m.read(&repo, &["work", "init"]);
        fs::create_dir_all(repo.join(".itl/events")).unwrap();
        fs::write(repo.join(".itl/events/pairs.toml"), include_str!("../../../../.itl/events/pairs.toml")).unwrap();
        m.read(&repo, &["work", "kinds", "update", "--by", "person"]);
        let mut pair = Self { m, repo, base, worker:String::new(), reviewer:String::new() };
        pair.worker = pair.join("Maker", "worker", WORKER);
        pair.reviewer = pair.join("Checker", "reviewer", REVIEWER);
        pair
    }

    fn join(&self, seat: &str, role: &str, who: &str) -> String {
        let data = json!({"seat":seat,"team":"test","round":"day-1","role":role});
        let id = digest(json!(["assignment",seat,"test","day-1"]));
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

    pub fn status(&self, who: &str, state: &str, phase: &str, base: &str, head: &str) -> String {
        let member = if who == WORKER { &self.worker } else { &self.reviewer };
        let hash = digest(json!([member,state,phase,base,head]));
        let id = &hash[..32];
        self.emit(who, "PairHandoff", id, &[member], json!({
            "member":member,"phase":phase,"revision":head,"base":base,"state":state,
            "digest":hash,"report":{"in":"pairs","id":hash}}));
        id.to_owned()
    }

    pub fn decision(&self, topic: &str, subject: &str, revision: &str, decision: &str, release: bool) -> String {
        let hash = digest(json!(topic));
        let data = json!({"sender":self.reviewer,"recipient":self.worker,"topic":topic,"earliest":"checkpoint",
            "revision":subject,"digest":hash,"note":{"in":"pairs","id":hash}});
        let id = digest(json!(["advice",data]));
        self.emit(REVIEWER, "PairAdvice", &id, &[&self.worker, &self.reviewer], data);
        if release {
            let boundary = digest(json!(["boundary",self.worker,topic]));
            self.emit(WORKER,"PairBoundary",&boundary,&[&self.worker],json!({"member":self.worker,"point":"checkpoint"}));
            let offer = format!("offer-{id}");
            self.emit(WORKER, "PairOffer", &offer, &[&id,&boundary],
                json!({"member":self.worker,"advice":id,"boundary":boundary}));
            self.emit(WORKER, "PairDecision", &format!("decision-{id}"), &[&offer], json!({
                "sender":self.reviewer, "recipient":self.worker,"advice":id,"topic":topic,"decision":decision,"revision":revision
            }));
        }
        id
    }

    pub fn commit(&self, parents: &[&str], text: &str) -> String {
        let mut args = vec!["-c","user.name=A","-c","user.email=a@example.invalid","commit-tree","HEAD^{tree}","-m",text];
        for parent in parents { args.extend(["-p",parent]); }
        self.m.git(&self.repo, &args).trim().to_owned()
    }

    pub fn why(&self, commit: &str) -> Value { self.m.json(&self.repo, &["why",commit,"--json=v2"]) }
    pub fn text(&self, commit: &str) -> String { self.m.read(&self.repo, &["why",commit,"--collaboration"]) }
}
