"""Freeze implicit job sources at the first committed tree after the requested briefs landed."""

from collections import defaultdict
import re

from factory.base import brief_paths, brief_record


def recorded(text, name):
    """Only a completed domain delivery supplies a landing. A successful setup is insufficient."""
    try:
        delivery, _ = brief_record.delivery(text)
        if not delivery or delivery.get("schema") != brief_record.DELIVERY_SCHEMA:
            return None
        result = delivery["results"]
        revision = result.get("resultRevision")
        if (delivery["briefId"] == name and result.get("status") in ("completed", "completed-with-caveats")
                and isinstance(revision, str) and re.fullmatch("[0-9a-f]{40}", revision)
                and any(run.get("phase") == "domain" and run.get("status") == "established"
                        and run.get("landedRevision") == revision for run in delivery["runs"])):
            return revision
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    return None


def first_ready(changes, submitted, results, ancestor):
    """Resolve in first-parent order. A result must already be in the candidate tree."""
    for commit in changes:
        if not ancestor(submitted, commit):
            continue
        landed = results(commit)
        if landed and all(ancestor(revision, commit) for revision in set(landed)):
            return commit
    return None


def first_source(git, head, submitted, names, job_paths):
    """Use the first qualifying tree on this head's first-parent history, including merges.
    Each commit says where its own copy lies. One that holds a brief in both folders qualifies for nothing.
    One that can't be read stops the search: passing over it could select later code."""
    paths = [path for name in names for path in brief_paths.copies(name)]

    def results(commit):
        present = git("ls-tree", "--name-only", commit, "--", *paths).stdout.splitlines()
        landed = []
        for name in names:
            try:
                path = brief_paths.select(name, present)
            except ValueError:
                return None
            revision = recorded(git("show", f"{commit}:{path}").stdout, name)
            if not revision:
                return None
            landed.append(revision)
        return landed

    try:
        if not results(head):
            return None
        # History before submission cannot contain the job. Include the submission itself.
        changes = git("log", "--first-parent", "--reverse", "--format=%H", head, "--not", submitted + "^@",
                      "--", *paths, *job_paths)

        def ancestor(earlier, later):
            return git("merge-base", "--is-ancestor", earlier, later, check=False).returncode == 0

        return first_ready(changes.stdout.splitlines(), submitted, results, ancestor)
    except (OSError, RuntimeError, UnicodeError):
        return None


def requested(job):
    return isinstance(job.get("links"), dict) and "afterBriefs" in job["links"]


def problem(job):
    names = job["links"]["afterBriefs"]
    if (not isinstance(names, list) or not names
            or not all(isinstance(n, str) and re.fullmatch("[a-z0-9][a-z0-9-]*", n) for n in names)
            or len(set(names)) != len(names)):
        return "afterBriefs needs distinct brief names"
    if "revision" in job or "source" in job:
        return "afterBriefs cannot override an explicit source revision"
    return None


def bind(jobs, git, head):
    """Resolve each cohort once per scan. Keep a waiting row so an older workspace cannot supply it."""
    groups = defaultdict(list)
    for index, (job, path, submitted) in enumerate(jobs):
        if not submitted or not requested(job):
            continue
        jobs[index] = job, path, None
        if not problem(job):
            groups[submitted, tuple(job["links"]["afterBriefs"])].append(index)
    for (submitted, names), indices in groups.items():
        paths = [jobs[i][1] for i in indices]
        source = first_source(git, head, submitted, names, paths)
        for i in indices:
            job, path, _ = jobs[i]
            jobs[i] = job, path, source


def waiting(job):
    return problem(job) or "waiting for a common source after the domain landings of " + ", ".join(job["links"]["afterBriefs"])
