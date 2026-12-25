#!/usr/bin/env python3
"""Tests for metrics.py, on made-up sessions. Run: python3 llm-dlc/tools/test_metrics.py"""
import hashlib
import json
import unittest

import metrics

PRICING = {"as_of": "2000-01-01", "models": {
    "m-a": {"input": 10, "output": 50, "cache_read": 1, "cache_write_5m": 12.5, "cache_write_1h": 20},
    "m-b": {"input": 1, "output": 5, "cache_read": 0.1, "cache_write_5m": 1.25, "cache_write_1h": 2}}}


def at(minute, second=0):
    return f"2000-01-01T{10 + minute // 60:02d}:{minute % 60:02d}:{second:02d}.000Z"


def prompt(ts, text):
    return {"type": "user", "timestamp": ts, "message": {"content": text}}


def usage(read=0, write=0, fresh=1, output=10, thinking=0, five=0):
    return {"input_tokens": fresh, "output_tokens": output, "cache_read_input_tokens": read,
            "cache_creation_input_tokens": write, "output_tokens_details": {"thinking_tokens": thinking},
            "cache_creation": {"ephemeral_5m_input_tokens": five, "ephemeral_1h_input_tokens": write - five}}


def reply(ts, mid, u, content=(), model="m-a", effort="low", **extra):
    return {"type": "assistant", "timestamp": ts, "effort": effort, **extra,
            "message": {"id": mid, "model": model, "usage": u, "content": list(content)}}


def tool(tid, name="Bash", **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def result(ts, tid, text="done", error=False):
    return {"type": "user", "timestamp": ts, "toolUseResult": {},
            "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": error}]}}


def compact(ts):
    return {"type": "system", "subtype": "compact_boundary", "timestamp": ts,
            "compactMetadata": {"trigger": "manual", "preTokens": 900, "postTokens": 90, "durationMs": 5000}}


def build(entries, commits=(), logs=None, subagents=()):
    manifest = {"session_id": "s", "log": {"sha256": "x"}, "commits": list(commits), "logs": logs or {}}
    return metrics.session(manifest, entries, list(subagents), PRICING, lambda s: s)


class Classify(unittest.TestCase):
    def test_only_work_opens_a_prompt(self):
        kinds = [metrics.prompt_kind(prompt(at(0), t)) for t in (
            "fix it", "/compact", "<command-name>/model</command-name>", "<local-command-stdout>x</local-command-stdout>",
            "<task-notification>x</task-notification>", "/home/x/file is broken",
            "<system-reminder>hi</system-reminder>", "<system-reminder>hi</system-reminder>real")]
        self.assertEqual([k and k[0] for k in kinds],
                         ["human", "command", "command", None, "task_notification", "human", None, "human"])
        self.assertIsNone(metrics.prompt_kind({**prompt(at(0), "x"), "isCompactSummary": True}))
        self.assertIsNone(metrics.prompt_kind({**prompt(at(0), "x"), "isMeta": True}))
        self.assertIsNone(metrics.prompt_kind(result(at(0), "t")))

    def test_bash_family(self):
        for command, family in (("cd a && FOO=1 sudo -n gradle build", "gradle"), ("(cd a; ./gradlew test)", "gradlew"),
                                ("for x in a; do echo; done", "shell"), ("cd a", "other"), ("/usr/bin/jj log | head", "jj")):
            self.assertEqual(metrics.bash_family(command), family, command)

    def test_error_kind(self):
        self.assertEqual(metrics.error_kind("Exit code 2\nboom"), "exit_code")
        self.assertEqual(metrics.error_kind("The user doesn't want to proceed"), "denied")
        self.assertEqual(metrics.error_kind("something else"), "other")


class Accounting(unittest.TestCase):
    def test_a_message_logged_per_block_counts_once(self):
        u = usage(write=1000, five=400, output=100, thinking=30)
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", u), reply(at(0, 2), "a", u)])
        t = s["totals"]
        self.assertEqual((t["api_calls"], t["output_tokens"], t["thinking_tokens"]), (1, 100, 30))
        self.assertEqual((t["cache_write_5m_tokens"], t["cache_write_1h_tokens"]), (400, 600))
        self.assertAlmostEqual(t["usd"], (10 + 100 * 50 + 400 * 12.5 + 600 * 20) / 1e6)
        self.assertAlmostEqual(t["uncached_usd"], (1001 * 10 + 100 * 50) / 1e6)

    def test_parallel_tools_are_not_counted_twice(self):
        s = build([prompt(at(0), "go"),
                   reply(at(0, 1), "a", usage(), [tool("t1"), tool("t2")]),
                   result(at(1, 1), "t1"), result(at(1, 1), "t2"),
                   reply(at(1, 2), "b", usage())])
        p = s["prompts"][0]
        self.assertEqual(sum(t["ms"] for t in s["tools"]), 120_000)
        self.assertEqual(p["tool_ms"], 60_000)
        self.assertEqual(p["agent_ms"], 62_000)

    def test_request_start_gives_model_time(self):
        s = build([prompt(at(0), "go"), {"type": "api-request", "id": "r", "timestamp": at(0, 1)},
                   reply(at(0, 31), "a", usage(), requestRef="r")])
        self.assertEqual(s["prompts"][0]["model_ms"], 30_000)

    def test_tool_outcomes(self):
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage(), [tool("t1", command="make"), tool("t2")]),
                   result(at(0, 2), "t1", "Exit code 1\nboom", error=True)])
        self.assertEqual([(t["status"], t["error_kind"], t["family"]) for t in s["tools"]],
                         [("error", "exit_code", "make"), ("no_result", None, None)])
        self.assertEqual(s["totals"]["tool_errors"], 1)

    def test_client_records_are_not_calls(self):
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage(), model="<synthetic>")])
        self.assertEqual(s["totals"]["api_calls"], 0)

    def test_reported_cost_shows_what_the_log_lacks(self):
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage(output=1000)),
                   {"type": "cost-state", "totalCostUSD": 0.5, "modelUsage": {}}])
        self.assertAlmostEqual(s["reported"]["unattributed_usd"], 0.5 - s["totals"]["usd"])

    def test_subagent_calls_count_but_not_their_wall_time(self):
        sub = [reply(at(0, 2), "x", usage(), [tool("st")]), result(at(0, 9), "st")]
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage())], subagents=[("agent1", sub)])
        self.assertEqual(s["totals"]["api_calls"], 2)
        self.assertEqual(s["prompts"][0]["api_calls"], 2)
        self.assertEqual(s["prompts"][0]["tool_ms"], 0)
        self.assertEqual(s["totals"]["subagents"], 1)


class Commits(unittest.TestCase):
    def test_a_log_line_count_cuts_the_session(self):
        entries = [prompt(at(0), "one"), reply(at(0, 1), "a", usage(output=1)),
                   prompt(at(1), "two"), reply(at(1, 1), "b", usage(output=2)),
                   prompt(at(2), "three"), reply(at(2, 1), "c", usage(output=4))]
        commits = [{"change_id": "c1", "summary": "First", "log_sha256": "l1"},
                   {"change_id": "c2", "summary": "Second", "log_sha256": "l2"}]
        logs = {"l1": {"lines": 2, "bytes": 1, "gzip_bytes": 1}, "l2": {"lines": 4, "bytes": 2, "gzip_bytes": 1}}
        s = build(entries, commits, logs)
        self.assertEqual([c["output_tokens"] for c in s["commits"]], [1, 2])
        self.assertEqual(s["commits"][1]["ts"], at(1, 1))
        self.assertEqual(s["after_last_commit"]["output_tokens"], 4)
        self.assertEqual([c["commit"] for c in s["calls"]], [0, 1, None])

    def test_a_withdrawn_log_has_no_place_but_does_not_break_the_rest(self):
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage())],
                  [{"change_id": "c1", "summary": "Gone", "log_sha256": "l1"}], {"l1": {"withdrawn": "leak"}})
        self.assertEqual(s["commits"][0]["api_calls"], 0)
        self.assertEqual(s["after_last_commit"]["api_calls"], 1)


class Grouping(unittest.TestCase):
    def test_serialized_metrics_match_the_original_scans(self):
        # The first commit cuts between the prompt and its main call. The child follows the prompt.
        entries = [prompt(at(1), "go →"),
                   reply(at(1, 4), "a", usage(write=1000), [tool("x", command="jj log"), tool("y"), tool("z")],
                         requestStart=at(1, 1)),
                   result(at(1, 9), "x"), result(at(1, 11), "y", "Exit code 1", error=True),
                   prompt(at(1, 40), "again"), reply(at(1, 50), "a2", usage(read=1000), requestStart=at(1, 45)),
                   compact(at(2)), compact(at(3)), prompt(at(4), "/model"), reply(at(4, 3), "a3", usage(read=90)),
                   prompt(at(5), "more"),
                   reply(at(5, 1), "b", usage(write=55), model="m-new"), compact(at(6))]
        child = [reply(at(0), "first", usage(), [tool("early")]), result(at(0, 2), "early", error=True),
                 reply(at(1, 14), "second", usage(fresh=5000), [tool("later")], model="m-b", requestStart=at(1, 12)),
                 result(at(1, 30), "later", error=True), reply(at(5, 2), "third", usage())]
        commits = [{"change_id": k, "log_sha256": k} for k in ("a", "b", "c", "d")]
        logs = {"a": {"lines": 1}, "b": {"lines": 1}, "c": {"withdrawn": "gone"}, "d": {"lines": 10}}
        whole = build(entries, commits, logs, [("child", child)])
        self.assertEqual([c["commit"] for c in whole["calls"]], [3, 3, 3, None, None, 0, None])
        self.assertEqual([w["api_calls"] for w in whole["windows"]], [2, 0, 2, 0])
        first = whole["windows"][0]
        self.assertEqual((first["started"], first["ended"]), (at(1, 1), at(1, 50)))
        self.assertEqual(whole["commits"][3]["agent_ms"], 13_000)
        self.assertEqual(whole["prompts"][0]["model_ms"], 3000)
        self.assertEqual(whole["prompts"][0]["tool_ms"], 7000)

        # Digests cover the UTF-8 output, including field order and final newline. The reference
        # metrics.py had SHA-256 64030849e835c5e22c047a5cc210782f674c3b0bf9572db3019fbd9cf39c0c86.
        bounded = metrics.bounded(whole)
        rollup = metrics.rollup([({"session_id": "s"}, bounded)], PRICING)
        for name, text, digest in (
            ("whole", metrics.dumps(whole), "5d4eef67668ff9f18f01f5ea9418c0c9973dffe4762b8e78c2f6fc42aff3c5c1"),
            ("bounded", metrics.dumps(bounded), "d7ffa1b6780ee8c305879a72fd7f78190164cf159259849cb1bd4a975de702af"),
            ("events", metrics.events(whole), "b672fba38d6c1ede80ee65abc8f2ac07b27d0dcf5b2d849bf1cb66ea3d2102ce"),
            ("rollup", metrics.dumps(rollup), "d61642d0846c91b0253a50d14385590386c8bf92144718eca4bb8307d732e069"),
        ):
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), digest, name)

    @staticmethod
    def dense(n):
        entries, commits, logs = [], [], {}
        for i in range(n):
            key = str(i)
            entries.extend([prompt(at(i), "go"), reply(at(i, 2), key, usage(), [tool(key)], requestStart=at(i, 1)),
                            result(at(i, 3), key, error=i % 10 == 0)])
            commits.append({"change_id": key, "log_sha256": key})
            logs[key] = {"lines": len(entries)}
            if i + 1 < n:
                entries.append(compact(at(i, 4)))
        return entries, commits, logs

    def test_each_grouping_reads_its_source_rows_once(self):
        class Counted(list):
            visits = 0

            def __iter__(self):
                for row in super().__iter__():
                    self.visits += 1
                    yield row

        for n in (128, 256, 512):
            doc = build(*self.dense(n))
            calls, tools = Counted(doc["calls"]), Counted(doc["tools"])
            metrics._prompt_rows(doc["prompts"], calls, tools)
            self.assertEqual((calls.visits, tools.visits), (n, n))

            prompts, calls, tools = Counted(doc["prompts"]), Counted(doc["calls"]), Counted(doc["tools"])
            metrics._summarize_commits(doc["commits"], prompts, calls, tools)
            self.assertEqual((prompts.visits, calls.visits, tools.visits), (n, n, n))

            prompts, calls = Counted(doc["prompts"]), Counted(doc["calls"])
            metrics._window_rows(n, prompts, calls)
            self.assertEqual((prompts.visits, calls.visits), (n, n))


class CacheEvents(unittest.TestCase):
    def causes(self, *entries):
        return [(e["cause"], e["also"]) for e in build([prompt(at(0), "go"), *entries])["cache_events"]]

    def test_each_cause(self):
        first = reply(at(0, 1), "a", usage(write=1000))
        self.assertEqual(self.causes(first, reply(at(1), "b", usage(read=1000, write=5))),
                         [("session_start", [])])
        self.assertEqual(self.causes(first, reply(at(1), "b", usage(read=1000, write=30_000))),
                         [("session_start", []), ("large_input", [])])
        self.assertEqual(self.causes(first, reply(at(1), "b", usage(write=1001), model="m-b"))[1],
                         ("model_switch", []))
        self.assertEqual(self.causes(first, reply(at(90), "b", usage(write=1001)))[1], ("cache_expired", []))
        self.assertEqual(self.causes(first, reply(at(1), "b", usage(write=1001), effort="high"))[1],
                         ("effort_change", []))
        self.assertEqual(self.causes(first, reply(at(1), "b", usage(write=1001)))[1], ("unexplained", []))

    def test_a_compaction_is_not_blamed_on_the_model_switch_beside_it(self):
        self.assertEqual(self.causes(reply(at(0, 1), "a", usage(write=1000)), compact(at(0, 30)),
                                     reply(at(1), "b", usage(write=99), model="m-b"))[1],
                         ("compaction", ["model_switch"]))

    def test_a_short_ttl_expires_sooner(self):
        short = reply(at(0, 1), "a", usage(write=1000, five=1000))
        self.assertEqual(self.causes(short, reply(at(9), "b", usage(write=1001)))[1], ("cache_expired", []))

    def test_a_large_input_is_paid_for_on_each_later_call(self):
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage(write=1000)),
                   reply(at(1), "b", usage(read=1000, write=30_000)),
                   reply(at(2), "c", usage(read=31_000)), reply(at(3), "d", usage(read=31_000))])
        e = s["cache_events"][1]
        self.assertEqual(e["later_calls"], 2)
        self.assertAlmostEqual(e["reread_usd"], 2 * 30_000 / 1e6)


class Bounded(unittest.TestCase):
    """A session's file: the whole document without its row for each model call and tool call."""

    def whole(self, day=0):
        stamp = lambda minute, second=0: at(minute, second).replace("-01T", f"-{day + 1:02d}T")
        return build([prompt(stamp(0), "go"),
                      reply(stamp(0, 1), "a", usage(output=10), [tool("t1", command="jj log")], effort="high"),
                      result(stamp(0, 31), "t1"),
                      reply(stamp(0, 40), "b", usage(read=5000, output=20), [tool("t2", command="cargo test")], model="m-b"),
                      result(stamp(2, 40), "t2", "Exit code 1", error=True),
                      prompt(stamp(5), "more"), reply(stamp(5, 1), "c", usage(read=9000, output=5), model="m-new")])

    def test_the_file_leaves_out_the_per_call_tables_and_names_their_text(self):
        whole = self.whole()
        file = metrics.bounded(whole)
        self.assertEqual((whole["schema"], file["schema"]), (metrics.WHOLE_SCHEMA, metrics.SCHEMA))
        self.assertEqual(set(whole) - set(file), {"calls", "tools"})
        self.assertEqual(set(file) - set(whole), {"events", "by_day"})
        text = metrics.events(whole)
        self.assertEqual(file["events"], {"schema": metrics.EVENTS_SCHEMA, "calls": 3, "tools": 2, "bytes": len(text.encode()),
                                          "sha256": hashlib.sha256(text.encode()).hexdigest()})
        self.assertEqual((json.loads(text)["calls"], json.loads(text)["tools"]), (whole["calls"], whole["tools"]))
        for table in ("totals", "time", "by_model", "by_tool", "windows", "commits", "cache_events"):
            self.assertEqual(file[table], whole[table], table)
        self.assertIs(metrics.bounded(file), file)                       # already one: left as it is
        read_back = json.loads(metrics.dumps(whole))                     # a file written before 2026-11-21, read from disk
        self.assertEqual(metrics.dumps(metrics.bounded(read_back)), metrics.dumps(file))
        self.assertLess(len(metrics.dumps(file)), len(metrics.dumps(whole)))

    def test_what_the_readers_took_from_the_rows_is_in_the_file(self):
        whole = self.whole()
        file = metrics.bounded(whole)
        usage_keys = list(metrics.tally([]))
        self.assertEqual(metrics.tally(file["by_day"]), {k: whole["totals"][k] for k in usage_keys})
        self.assertEqual([d["date"] for d in file["by_day"]], [whole["calls"][0]["start"][:10]])
        first, second = file["prompts"]
        self.assertEqual({k: v for k, v in first.items() if k in whole["prompts"][0]}, whole["prompts"][0])
        self.assertEqual(first["peak_context_tokens"], max(c["context_tokens"] for c in whole["calls"][:2]))
        self.assertEqual(first["efforts"], ["high", "low"])
        self.assertEqual([(r["model"], r["api_calls"]) for r in first["by_model"]], [("m-a", 1), ("m-b", 1)])
        self.assertEqual(sum(r["usd"] for r in first["by_model"]), first["usd"])
        self.assertEqual(second["by_model"], [{"model": "m-new", "api_calls": 1, "usd": 0.0}])  # no price: counted, at nothing

    def test_the_files_over_all_sessions_are_the_same_from_the_file_as_from_the_whole_document(self):
        one, two = self.whole(), self.whole(day=1)
        pairs = lambda docs: [({"session_id": f"s{i}"}, doc) for i, doc in enumerate(docs)]
        from_whole = metrics.rollup(pairs([one, two]), PRICING)
        from_files = metrics.rollup(pairs([metrics.bounded(one), metrics.bounded(two)]), PRICING)
        self.assertEqual(metrics.dumps(from_files), metrics.dumps(from_whole))
        self.assertEqual(from_files["schema"], metrics.ROLLUP_SCHEMA)
        self.assertEqual([d["api_calls"] for d in from_files["by_day"]], [3, 3])
        self.assertEqual(from_files["totals"]["api_calls"], 6)
        self.assertEqual((from_files["totals"]["tool_errors"], from_files["totals"]["unpriced_calls"]), (2, 2))
        bash = next(r for r in from_files["by_tool"] if r["name"] == "Bash")
        self.assertEqual((bash["calls"], bash["errors"], bash["total_ms"], bash["max_ms"]), (4, 2, 2 * 150_000, 120_000))
        self.assertNotIn("median_ms", bash)                              # not to be had from two sessions' medians
        self.assertEqual(metrics.bounded(one)["by_tool"][0]["median_ms"], metrics.median([30_000, 120_000]))  # a session's file has its own
        self.assertEqual([r["model"] for r in from_files["by_model"]][-1], "m-new")


class Output(unittest.TestCase):
    def test_text_is_cleaned_after_it_is_cut(self):
        seen = []
        s = metrics.session({"session_id": "s", "log": {}, "commits": []},
                            [prompt(at(0), "word " * 100)], [], PRICING, lambda t: seen.append(t) or "CLEAN")
        self.assertEqual(s["prompts"][0]["text"], "CLEAN")
        self.assertLessEqual(len(seen[0]), metrics.TEXT_LIMIT)

    def test_rows_get_a_line_each_and_stay_json(self):
        doc = {"schema": "x", "totals": {"a": 1}, "rows": [{"b": 1}, {"b": 2}], "none": []}
        text = metrics.dumps(doc)
        self.assertEqual(json.loads(text), doc)
        self.assertIn('    {"b":1},\n    {"b":2}\n', text)

    def test_rollup_merges_a_commit_across_sessions(self):
        commit = {"change_id": "c1", "summary": "Shared", "log_sha256": "l"}
        logs = {"l": {"lines": 2}}
        one = build([prompt(at(0), "a"), reply(at(0, 1), "a", usage(output=1))], [commit], logs)
        two = build([prompt(at(9), "b"), reply(at(9, 1), "b", usage(output=2))], [commit], logs)
        r = metrics.rollup([({"session_id": "s1"}, one), ({"session_id": "s2"}, two),
                            ({"session_id": "empty"}, build([]))], PRICING)
        self.assertEqual(r["totals"]["sessions"], 2)
        self.assertEqual(len(r["commits"]), 1)
        self.assertEqual((r["commits"][0]["sessions"], r["commits"][0]["output_tokens"]), (["s1", "s2"], 3))
        self.assertEqual(r["by_day"][0]["prompts"], 2)

    def test_a_call_over_a_models_long_context_size_is_priced_at_its_long_context_rates(self):
        pricing = {"models": {"m-long": {"input": 2, "output": 10, "cache_read": 0.1, "cache_write_5m": 2.5, "cache_write_1h": 5,
                                         "long_context": {"above": 272_000, "input": 4, "output": 15, "cache_read": 0.2,
                                                          "cache_write_5m": 5, "cache_write_1h": 10}}}}
        call = lambda fresh, cached: {"model": "m-long", "input_tokens": fresh, "output_tokens": 1_000_000, "cache_read_tokens": cached,
                                      "cache_write_tokens": 0, "cache_write_5m_tokens": 0, "cache_write_1h_tokens": 0}
        self.assertEqual(metrics.costs(call(72_000, 200_000), pricing), (round(0.144 + 10 + 0.02, 6), round(0.544 + 10, 6)))  # at the size
        self.assertEqual(metrics.costs(call(72_001, 200_000), pricing), (round(0.288004 + 15 + 0.04, 6), round(1.088004 + 15, 6)))  # over it
        self.assertEqual(metrics.costs({**call(1_000_000, 0), "model": "m-a"}, PRICING)[0], 60.0)  # a model with one price

    def test_an_unknown_model_is_flagged_not_priced_at_zero_silently(self):
        s = build([prompt(at(0), "go"), reply(at(0, 1), "a", usage(), model="m-new")])
        self.assertEqual(s["totals"]["unpriced_calls"], 1)
        self.assertIsNone(s["calls"][0]["usd"])

    def test_an_empty_log_gives_an_empty_file(self):
        s = build([])
        self.assertEqual((s["totals"]["api_calls"], s["time"]["elapsed_ms"]), (0, 0))
        self.assertEqual(len(s["windows"]), 1)


if __name__ == "__main__":
    unittest.main()
