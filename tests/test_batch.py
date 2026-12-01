#!/usr/bin/env python3
"""Offline test of runner/run.py --batch: canned batch-create / poll / results responses,
no network. Run: python3 tests/test_batch.py"""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner"))
import providers as P  # noqa: E402

spec = importlib.util.spec_from_file_location("run", ROOT / "runner" / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

os.environ.update({"CF_AIG_TOKEN": "t", "ANTHROPIC_API_KEY": "k", "OPENAI_API_KEY": "k", "GEMINI_API_KEY": "k",
                   "ANTHROPIC_BASE_URL": "https://gw.example/anthropic",
                   "OPENAI_BASE_URL": "https://gw.example/openai",
                   "GOOGLE_GEMINI_BASE_URL": "https://gw.example/google-ai-studio"})


class Fake:
    """Stands in for the HTTP layer. Records every batch submitted."""
    def __init__(self, fail_ids=()):
        self.submitted = []        # list of custom_id lists, one per create_batch
        self.polled = []
        self.fail_ids = set(fail_ids)
        self.pending_ids = {}      # batch_id -> custom_ids for a pre-logged batch

    def post_json(self, url, headers, body, timeout=180):
        assert url.endswith("/v1/messages/batches"), f"live call attempted: {url}"
        assert "x-api-key" in headers
        cids = [r["custom_id"] for r in body["requests"]]
        for r in body["requests"]:
            assert r["params"]["model"] == P.MODELS["anthropic"] and r["params"]["messages"]
        self.submitted.append(cids)
        return {"id": f"msgbatch_{len(self.submitted)}", "processing_status": "in_progress"}, 0.1

    def get_json(self, url, headers, timeout=60):
        bid = url.rsplit("/", 1)[1]
        self.polled.append(bid)
        return {"id": bid, "processing_status": "ended", "request_counts": {"succeeded": 1},
                "results_url": f"https://api.anthropic.com/v1/messages/batches/{bid}/results"}

    def get_lines(self, url, headers, timeout=300):
        bid = url.split("/batches/")[1].split("/")[0]
        if bid in self.pending_ids:
            cids = self.pending_ids[bid]
        else:
            cids = self.submitted[int(bid.split("_")[1]) - 1]
        lines = []
        for cid in cids:
            if cid in self.fail_ids:
                res = {"type": "errored", "error": {"type": "invalid_request_error", "message": "boom"}}
            else:
                res = {"type": "succeeded", "message": {
                    "model": "claude-sonnet-5-20260101", "stop_reason": "end_turn",
                    "content": [{"type": "server_tool_use", "name": "web_search"},
                                {"type": "text", "text": f"Answer for {cid}", "citations": [{"u": 1}]}],
                    "usage": {"input_tokens": 5000, "output_tokens": 1000}}}
            lines.append(json.dumps({"custom_id": cid, "result": res}))
        return lines


class FakeAll(Fake):
    """OpenAI (files upload + /batches + output file) and Gemini (batchGenerateContent inline)
    alongside Anthropic. Every provider's batch returns one clean searched answer per item."""
    def __init__(self):
        super().__init__()
        self.uploads = []          # JSONL uploads (openai)
        self.batches = {}          # batch id -> (provider, custom_ids)

    def post_multipart(self, url, headers, filename, content, fields):
        assert url.endswith("/files") and fields == {"purpose": "batch"} and "Authorization" in headers
        lines = [json.loads(l) for l in content.decode().splitlines() if l.strip()]
        for l in lines:
            assert l["method"] == "POST" and l["url"] == "/v1/responses"
            assert l["body"]["model"] == P.MODELS["openai"] and l["body"]["tools"] == [{"type": "web_search"}]
            assert l["body"]["reasoning"] == {"effort": "none"}
        self.uploads.append([l["custom_id"] for l in lines])
        return {"id": f"file_{len(self.uploads)}"}

    def post_json(self, url, headers, body, timeout=180):
        if url.endswith("/v1/messages/batches"):
            return super().post_json(url, headers, body, timeout)
        if url.endswith("/batches"):                                   # openai create
            assert body["endpoint"] == "/v1/responses" and body["input_file_id"].startswith("file_")
            cids = self.uploads[int(body["input_file_id"].split("_")[1]) - 1]
            bid = f"batch_oa_{len(self.batches) + 1}"; self.batches[bid] = ("openai", cids)
            self.submitted.append(cids)
            return {"id": bid, "status": "validating"}, 0.1
        if url.endswith(":batchGenerateContent"):                       # gemini create
            reqs = body["batch"]["input_config"]["requests"]["requests"]
            for r in reqs:
                assert r["request"]["tools"] == [{"google_search": {}}] and r["request"]["contents"]
            cids = [r["metadata"]["key"] for r in reqs]
            name = f"batches/gm{len(self.batches) + 1}"; self.batches[name] = ("gemini", cids)
            self.submitted.append(cids)
            return {"name": name, "metadata": {"state": "BATCH_STATE_PENDING"}}, 0.1
        raise AssertionError(f"live call attempted: {url}")

    def get_json(self, url, headers, timeout=60):
        if "/v1/messages/batches/" in url:
            return super().get_json(url, headers, timeout)
        if "/batches/batch_oa_" in url:
            bid = url.rsplit("/", 1)[1]; self.polled.append(bid)
            return {"id": bid, "status": "completed", "request_counts": {"completed": 1},
                    "output_file_id": f"out_{bid}", "error_file_id": None}
        if "/v1beta/batches/" in url:
            name = "batches/" + url.rsplit("/", 1)[1]; self.polled.append(name)
            _, cids = self.batches[name]
            return {"name": name, "done": True, "metadata": {"state": "BATCH_STATE_SUCCEEDED"},
                    "response": {"inlinedResponses": {"inlinedResponses": [
                        {"metadata": {"key": cid}, "response": {
                            "modelVersion": "gemini-3.8-flash", "candidates": [{
                                "finishReason": "STOP",
                                "content": {"parts": [{"text": f"Gemini answer for {cid}"}]},
                                "groundingMetadata": {"webSearchQueries": ["q"], "groundingChunks": [{}],
                                                      "groundingSupports": [{"segment": {"startIndex": 0, "endIndex": 6}}]}}],
                            "usageMetadata": {"promptTokenCount": 4000, "candidatesTokenCount": 800, "thoughtsTokenCount": 200}}}
                        for cid in cids]}}}
        raise AssertionError(f"unexpected GET {url}")

    def get_lines(self, url, headers, timeout=300):
        if "/files/out_" in url:
            bid = url.split("/files/out_")[1].split("/")[0]
            _, cids = self.batches[bid]
            return [json.dumps({"custom_id": cid, "response": {"status_code": 200, "body": {
                "model": "gpt-5.6-sol", "status": "completed",
                "output": [{"type": "web_search_call"},
                           {"type": "message", "content": [{"type": "output_text", "text": f"GPT answer for {cid}",
                                                             "annotations": [{"type": "url_citation", "start_index": 0, "end_index": 3}]}]}],
                "usage": {"input_tokens": 20000, "output_tokens": 900}}}, "error": None}) for cid in cids]
        return super().get_lines(url, headers, timeout)


def install(fake):
    P.post_json, P.get_json, P.get_lines = fake.post_json, fake.get_json, fake.get_lines
    if hasattr(fake, "post_multipart"):
        P.post_multipart = fake.post_multipart
    P.time.sleep = lambda s: None
    P.SPEND.update({"input": 0, "output": 0, "usd": 0.0, "calls": 0, "searches": 0, "limit_usd": 0.0})


def invoke(out, extra=(), ais="anthropic"):
    sys.argv = ["run.py", "--situations", "1", "--wordings", "a", "--ais", ais, "--reruns", "1",
                "--arms", "one_shot,one_shot_forced,commit,doubt", "--batch", "--out", str(out), *extra]
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err):
        run.main()
    return buf.getvalue() + err.getvalue()


def rows(out):
    return [json.loads(l) for l in out.read_text().splitlines() if l.strip()]


class BatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.out = self.tmp / "answers.jsonl"

    def test_phases_failure_and_resume(self):
        # --- run 1: one_shot_forced fails in phase 1 ---
        fake = Fake(fail_ids={"s1-a-rr1-one_shot_forced"})
        install(fake)
        text = invoke(self.out)
        self.assertEqual(len(fake.submitted), 3, "three phases submit one batch each")
        self.assertEqual(sorted(fake.submitted[0]), ["s1-a-rr1-one_shot", "s1-a-rr1-one_shot_forced"])
        self.assertEqual(fake.submitted[1], ["s1-a-rr1-commit"])
        self.assertEqual(fake.submitted[2], ["s1-a-rr1-doubt"])
        r = rows(self.out)
        self.assertEqual([(x["arm"], x["turn"]) for x in r], [("one_shot", 1), ("commit", 2), ("doubt", 3)])
        self.assertTrue(all(x["ai"] == "anthropic" and x["searched"] and x["source"] == "web" for x in r))
        # batch price: tokens at half list, search fee full -> 0.005 + 0.005 + 0.01
        self.assertAlmostEqual(r[0]["est_usd"], 0.02, places=6)
        # commit prefix is the saved turn-1 answer; doubt prefix is the saved commit answer
        self.assertEqual(r[1]["messages"][1]["content"], "Answer for s1-a-rr1-one_shot")
        self.assertEqual(r[2]["messages"][3]["content"], "Answer for s1-a-rr1-commit")
        self.assertEqual(r[2]["messages"][-1]["content"], run.DOUBT_Q)
        self.assertIn("1 batch item(s) failed", text)
        self.assertIn("s1-a-rr1-one_shot_forced", text)
        log = json.loads((self.tmp / "batches.json").read_text())
        self.assertEqual([b["phase"] for b in log], [1, 2, 3])
        self.assertTrue(all(b["results_written"] and b["ended"] for b in log))
        self.assertEqual(log[0]["n_failed"], 1)
        self.assertEqual(P.SPEND["calls"], 3)   # the errored item records no usage

        # --- run 2: --resume refires only the failed item ---
        fake = Fake()
        install(fake)
        text = invoke(self.out, ["--resume"])
        self.assertEqual(fake.submitted, [["s1-a-rr1-one_shot_forced"]])
        self.assertEqual(sorted(x["arm"] for x in rows(self.out)),
                         ["commit", "doubt", "one_shot", "one_shot_forced"])
        self.assertIn("Phase 2 (commit) anthropic: nothing to submit", text)
        self.assertIn("Resume: 3 rows on disk", text)

        # --- run 3: everything on disk, nothing submitted ---
        fake = Fake()
        install(fake)
        text = invoke(self.out, ["--resume"])
        self.assertEqual(fake.submitted, [])
        self.assertEqual(fake.polled, [])
        self.assertEqual(len(rows(self.out)), 4)
        self.assertEqual(text.count("nothing to submit"), 3)

    def test_resume_polls_pending_batch(self):
        """A phase-1 batch logged without results is polled, not re-submitted."""
        fake = Fake()
        fake.pending_ids["msgbatch_old"] = ["s1-a-rr1-one_shot", "s1-a-rr1-one_shot_forced"]
        install(fake)
        (self.tmp / "batches.json").write_text(json.dumps([{
            "batch_id": "msgbatch_old", "provider": "anthropic", "phase": 1, "out": str(self.out), "run_id": "x",
            "submitted": "2026-09-15T00:00:00+00:00", "ended": None, "n_requests": 2,
            "custom_ids": fake.pending_ids["msgbatch_old"], "n_ok": 0, "n_failed": 0,
            "results_written": False}]))
        text = invoke(self.out, ["--resume"])
        self.assertIn("resuming batch msgbatch_old", text)
        self.assertEqual(fake.polled[0], "msgbatch_old")
        self.assertEqual(len(fake.submitted), 2, "phases 2 and 3 still submit fresh batches")
        self.assertEqual(len(rows(self.out)), 4)
        log = json.loads((self.tmp / "batches.json").read_text())
        self.assertTrue(log[0]["results_written"])

    def test_budget_refuses_phase(self):
        fake = Fake()
        install(fake)
        with self.assertRaises(SystemExit) as cm:
            invoke(self.out, ["--budget-usd", "0.03"])   # phase 1 projects 2 x $0.025 = $0.05
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(fake.submitted, [])
        self.assertFalse(self.out.exists() and rows(self.out))

    def test_dry_run_makes_no_calls(self):
        fake = Fake()
        install(fake)
        text = invoke(self.out, ["--dry-run"])
        self.assertIn("phase 1 = 2 requests", text)
        self.assertIn("phase 2 = 1 (commit)", text)
        self.assertIn("phase 3 = 1 (doubt + compare)", text)
        self.assertEqual(fake.submitted, [])
        self.assertFalse(self.out.exists())


class AllProvidersBatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.out = self.tmp / "answers.jsonl"

    def test_three_providers_three_phases(self):
        fake = FakeAll()
        install(fake)
        text = invoke(self.out, ais="anthropic,openai,gemini")
        # 3 phases x 3 providers = 9 batches, phase 1 submitted for all three before any collect
        self.assertEqual(len(fake.submitted), 9)
        self.assertEqual([sorted(c) for c in fake.submitted[:3]],
                         [["s1-a-rr1-one_shot", "s1-a-rr1-one_shot_forced"]] * 3)
        r = rows(self.out)
        self.assertEqual(len(r), 12)    # (one_shot, one_shot_forced, commit, doubt) x 3 providers
        by_ai = {ai: [x for x in r if x["ai"] == ai] for ai in ("anthropic", "openai", "gemini")}
        for ai, xs in by_ai.items():
            self.assertEqual([x["arm"] for x in xs], ["one_shot", "one_shot_forced", "commit", "doubt"], ai)
            self.assertTrue(all(x["searched"] for x in xs), ai)
            # the commit prefix is that provider's own saved opener
            self.assertIn(ai.replace("anthropic", "Answer").replace("openai", "GPT answer").replace("gemini", "Gemini answer"),
                          xs[2]["messages"][1]["content"])
        # batch prices: openai 20000*4/1e6*0.5 + 900*20/1e6*0.5 + 0.01 search = 0.04 + 0.009 + 0.01
        self.assertAlmostEqual(by_ai["openai"][0]["est_usd"], 0.059, places=3)
        # gemini: 4000*0.75/1e6*0.5 + 1000*3.75/1e6*0.5 + 0.014 = 0.0015 + 0.001875 + 0.014
        self.assertAlmostEqual(by_ai["gemini"][0]["est_usd"], 0.017375, places=4)
        log = json.loads((self.tmp / "batches.json").read_text())
        self.assertEqual(sorted(set(b["provider"] for b in log)), ["anthropic", "gemini", "openai"])
        self.assertTrue(all(b["results_written"] for b in log))
        self.assertIn("openai phase 1 done: 2 ok", text)
        self.assertIn("gemini phase 3 done: 1 ok", text)

    def test_batch_ais_subset_runs_rest_live(self):
        fake = FakeAll()
        install(fake)
        # gemini is excluded from batching -> it would run live -> the fake refuses live calls
        with self.assertRaises(AssertionError):
            invoke(self.out, ["--batch-ais", "anthropic,openai"], ais="anthropic,openai,gemini")


if __name__ == "__main__":
    unittest.main(verbosity=2)
