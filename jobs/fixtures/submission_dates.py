"""Two sources for the same date observations. Each call owns its mutable inputs."""
import contextlib
import io
import json
import subprocess
from unittest import mock


class SubmissionDates:
    def from_receipts(self):
        from types import SimpleNamespace
        import pipeline

        today, reused = "20311202-090000-first", "20311201-090000-second"
        at = "2031-12-02T09:00:00+00:00"
        jobs, receipts = [], []
        for ident, title, when in ((today, "Submitted when its id says", at),
                                   (reused, "Made again from an earlier request", "2031-12-02T19:33:10+00:00")):
            spec = dict(title=title, submitted={"at": when})
            jobs.append({**pipeline.submission_fields(ident, spec), **spec, "state": "queued"})
            receipts.append(dict(id=ident, title=title, job={"spec": spec}, status="passed", summary="done",
                                 steps=[], attention=[], outputs=[], operationalReasons=[], sourceCommit="a" * 40, finishedAt=when))
        view = dict(jobs=jobs, snapshot={"revision": "a" * 40})
        status = "\n".join(pipeline.legacy_rows(view)["pending"])

        def render(fmt):
            out = io.StringIO()
            with mock.patch.object(pipeline, "load_results", return_value=receipts), contextlib.redirect_stdout(out):
                self.assertEqual(pipeline.cmd_report(SimpleNamespace(format=fmt, ids=[])), 0)
            return out.getvalue()

        return today, reused, at, view, status, render("markdown"), json.loads(render("json"))

    def from_jobs(self):
        from test_formats import Repo
        repo = Repo()
        self.addCleanup(repo.close)
        today = repo.submit2("Submitted when its id says", "build", "--run", "true")
        reused = repo.submit2("Made again from an earlier request", "build", "--run", "true")
        job = repo.job(reused)
        job["submitted"]["at"] = "2031-12-02T19:33:10+00:00"
        repo.job_path(reused).write_text(json.dumps(job, indent=2) + "\n")
        revision = repo.commit("jobs")
        # Compare against the submitted revision, even if collection changes the working files.
        original = subprocess.check_output(["git", "show", f"{revision}:{repo.job_rel(today)}"], cwd=repo.dir)
        view = json.loads(repo.pipeline("view", "--rev", "HEAD").stdout)
        status = repo.pipeline("status", "--rev", "HEAD").stdout
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        return (today, reused, json.loads(original)["submitted"]["at"], view, status,
                repo.pipeline("report").stdout, json.loads(repo.pipeline("report", "--format", "json").stdout))
