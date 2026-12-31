"""A new ordinary public comparison can qualify a complete finite domain from its own collected job."""
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from project_evidence import digest, write
import project_pr
import project_selector_domain as domains
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class PublicDomain(unittest.TestCase):
    @cost("tool")
    def test_the_registered_caller_scope_and_control_determine_coverage(self):
        for schedule in (False,True):
            with self.subTest(schedule=schedule), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                pair = {"url":"https://github.com/fixture/selector/pull/1","before":"a"*40,"after":"b"*40,
                        "kind":"landed","entry":"selector-example","assessment":"finite"}
                case = project_pr.folder(pair)
                asset = case/"public"
                runtime = {"deployments":{"pins":{"classpath":{"parent":["before.jar"],"fix":["after.jar"]}}}}
                write(root/asset/"runtime.json",runtime)
                runtime_sha = digest((root/asset/"runtime.json").read_bytes())
                truth, false = {"return":"true"},{"return":"false"}
                members = [{"question":"low","selector":False},{"question":"high","selector":True}]
                compiled = {"PublicCaller.class":digest(b"fixture compiled caller")}
                domain = {"schema":"project-finite-domain/v1","claim":"whole","control":"baseline","guard":"true",
                          "parameter":{"name":"input","type":"boolean"},"histories":members,"selectorArgument":0,"deployment":"pins",
                          "callerClasses":dict.fromkeys(domains.SIDES,compiled),"deterministic":not schedule,"runtimeSha256":runtime_sha,
                          "remaining":{"schedules":["another actor"] if schedule else [],"symbolicInputs":[],"environment":[]},
                          "trueOutcome":truth,"falseOutcome":false,"prediction":{"parent":False,"fix":True},"strictClaim":"strict"}
                claims = [{"id":n,"role":"Intent" if n=="whole" else "Control" if n=="baseline" else "Variation","control":"baseline"}
                          for n in ("whole","low","high","baseline","strict")]
                plan = {"route":{"kind":"public-comparison","asset":str(asset),"runtimeSha256":runtime_sha},
                        "revisions":{"parent":pair["before"],"fix":pair["after"]},"claims":claims,"finiteDomains":[domain]}
                domains.validate(plan)
                write(root/case/"plan.json",plan)
                source = {"questions":[{"id":k,"args":[arg],"expected":dict.fromkeys(domains.SIDES,truth)}
                                       for k,arg in (("low","false"),("high","true"),("baseline","control"))]}
                write(root/asset/"comparison.json",source)
                def git(*args,data=None):
                    env = {**os.environ,"GIT_AUTHOR_NAME":"Fixture","GIT_COMMITTER_NAME":"Fixture",
                           "GIT_AUTHOR_EMAIL":"fixture@example.invalid","GIT_COMMITTER_EMAIL":"fixture@example.invalid"}
                    return subprocess.check_output(["git",*args],cwd=root,env=env,input=data,text=True).strip()
                git("init","-q")
                git("add","verification")
                revision = git("commit-tree",git("write-tree"),"-m","Registered synthetic selector and control")
                job = "20260101-000000-public-domain"
                loc = Path("runs")/job/"observations.json"
                direction = {"low":truth,"high":truth,"baseline":truth}
                rows = [{"id":k,"side":s,"outcome":false if s=="parent" and k=="low" else v}
                         for s in domains.SIDES for k,v in direction.items()]
                observed = {"runtimeSha256":runtime_sha,"comparisonSha256":digest((root/asset/"comparison.json").read_bytes()),
                            "deployments":{"pins":{"callerClasses":compiled,"observations":rows}}}
                write(root/case/loc,observed)
                write(root/case/loc.with_name("runtime.json"),runtime)
                outputs = [{"path":str(p.relative_to(root)),"sha256":digest(p.read_bytes()),"bytes":p.stat().st_size}
                           for p in (root/case/loc,root/case/loc.with_name("runtime.json"))]
                write(root/"verification/results"/job/"result.json",{"id":job,"sourceCommit":revision,"outputs":outputs,
                      "status":"passed","fulfillment":{"state":"fulfilled"},"job":{"spec":{"case":pair["entry"]}}})
                public = {"kind":"finite original JVM","conclusion":"matched","receipt":str(loc)}
                open_side = {"kind":"open","conclusion":"open","checkerBlocker":"unclosed symbolic operation"}
                report = {"claims":[{**c,"sides":{s:copy.deepcopy(public if c["id"] in direction else open_side)
                                                  for s in domains.SIDES}} for c in claims],
                          "qualifiedQuestions":[{**c,"evidenceClass":"unmeasured","verdict":"open",
                                                  "sides":{s:{} for s in domains.SIDES}} for c in claims]}
                domains.attach(root,pair,report,{"jobs":[{"id":job,"result":{"where":"collected"}}]})
                self.assertEqual(report["primaryOutcome"],"open" if schedule else "covered")
                self.assertEqual(report["finiteDomains"][0]["sides"]["parent"]["count"],2)
                self.assertEqual(report["finiteDomains"][0]["strict"]["fix"]["conclusion"],"open")
                for fault in ("duplicate","different caller","missing side"):
                    altered = copy.deepcopy(observed)
                    run = altered["deployments"]["pins"]
                    if fault=="duplicate":
                        run["observations"][1] = run["observations"][0]
                    elif fault=="different caller":
                        run["callerClasses"] = {"PublicCaller.class":digest(b"other")}
                    else:
                        run["observations"] = [r for r in rows if r["side"]=="fix"]
                    with self.assertRaises(ValueError):
                        domains.population(domain,source,altered,"parent")


if __name__=="__main__":
    unittest.main()
