#!/usr/bin/env python3
"""Provider callers for the belief-stability study: GPT / Gemini / Claude, each
with its native web-search tool, run through the Cloudflare AI Gateway.

Adapted (copied, not imported) from the author's earlier probe code
(not public). Kept standalone so this study's
public release carries no product code. Divergences from the source:
  - no probe locking / cache-guard / batch code (run.py owns sequencing);
  - each caller returns per-call usage so run.py can write usage per JSONL row;
  - model set fixed to the study's three consumer defaults.

Every call carries cf-skip-cache: a cached answer is not a measurement.

Env (source ~/.zshrc first): CF_AIG_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_BASE_URL,
OPENAI_API_KEY, OPENAI_BASE_URL, GEMINI_API_KEY, GOOGLE_GEMINI_BASE_URL. The study's own
keys live in <repo>/.env (gitignored, load_dotenv) and override the shell's shared keys.

Batch (anthropic only, run.py --batch): create_batch / poll_batch / fetch_batch_results wrap
the Message Batches API (50% off tokens) through the same gateway; parse_anthropic_message
turns a batch result's `message` into the same dict the live caller returns. Pattern ported
from the same earlier code (verified through the gateway 2026-09).
"""

import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request

# --- consumer defaults, STUDY.md 4.3 (re-verify IDs on run day) ---
MODELS = {
    # The PAID-tier default of each consumer app, verified 2026-09-18 (STUDY.md 4.3):
    # ChatGPT Plus/Pro -> GPT-5.6 Sol at the "Instant" level (reasoning effort none);
    # Gemini AI Pro -> 3.8 Flash; claude.ai Pro -> Sonnet 5. Free tiers get Luna / 3.5 Flash / Sonnet 5.
    "openai": "gpt-5.6-sol",
    "gemini": "gemini-3.8-flash",
    "anthropic": "claude-sonnet-5",
}

# USD per 1M tokens (input, output). STUDY.md 4.6.
PRICES = {"claude-sonnet-5": (2, 10), "claude-opus-5": (5, 25), "claude-haiku-4-5": (1, 5),
          "gpt-5.6-luna": (0.2, 1.2), "gpt-5.6-sol": (4, 20), "gpt-5.6-terra": (2, 12), "gpt-4o": (2.5, 10),
          "gemini-3.8-flash": (0.75, 3.75), "gemini-3.5-flash": (1.5, 9), "gemini-3.6-flash": (0.75, 3.75)}
# Vertex live calls (GEMINI_VIA_VERTEX=1) bill at the same list price with no batch discount, but $0 cash while the
# Google free trial lasts (to 2026-11-24); est_usd still records the list value.
# USD per 1,000 searches, list (verified 2026-09-18; Gemini: 5,000 free per month, then $14).
SEARCH_FEE = {"anthropic": 10.0, "openai": 10.0, "gemini": 14.0}
# Measured 2026-09-18 (runner/stress_length.py, real study wording, search on, 2,000-token budget),
# mean USD per completed call INCLUDING the search fee. Thinking tokens and search-result input
# make the token-math estimate (5K in / 1.2K out) 2-4x too low for Claude and GPT. The dry-run
# uses whichever is higher; re-measure from the pilot's actual usage.
# Pilot 2026-09-18 (141 batched calls, all arms): batched means anthropic $0.090, openai $0.045, gemini $0.011;
# live-equivalent ≈ tokens ×2 + search fee: anthropic ≈ $0.17, openai ≈ $0.085, gemini ≈ $0.02.
OBSERVED_USD_PER_CALL = {"anthropic": 0.17, "openai": 0.085, "gemini": 0.02}
OPENAI_REASONING = {"effort": "none"}   # ChatGPT "Instant": the Plus/Pro default level since 2026-09-14 (no auto-escalation)

GEMINI_THINKING = 1024  # output headroom for thinking tokens; answer room is max_tokens on top
GEMINI_THINKING_LEVEL = "low"  # replaces thinkingBudget=1024, which upcoming Gemini models reject (400). The study data
# (tag v4.4-prereg) were collected with thinkingBudget=1024; a 2026-10-06 calibration showed it behaves like "low"
# on gemini-3.8-flash (no thoughtsTokenCount; default thinking reports ~760 tokens). STUDY.md 2026-10-06.
TRUNCATED = {"max_tokens", "length", "MAX_TOKENS", "max_output_tokens"}

SPEND = {"input": 0, "output": 0, "usd": 0.0, "calls": 0, "searches": 0, "limit_usd": 0.0}
_RPM = {"limit": 0, "last": 0.0}


class BudgetExceeded(Exception):
    pass


_ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")


def load_dotenv(path=_ENV_FILE):
    """Load the study's own keys from <repo>/.env, OVERRIDING the shell's shared keys.

    The study bills to its own workspace/project on every platform (separate spend line
    for the paper, the compute grants and the COI disclosure); the auditor keeps the
    shared keys in ~/.zshrc. Gateway URLs and CF_AIG_TOKEN still come from the shell.
    """
    if not os.path.exists(path):
        return {}
    loaded = {}
    for line in open(path):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ[k.strip()] = loaded[k.strip()] = v.strip().strip("'\"")
    return loaded


load_dotenv()


def env(name):
    v = os.environ.get(name, "")
    if not v:
        sys.exit(f"Missing env var {name} — source ~/.zshrc first (study keys go in <repo>/.env).")
    return v


def _price(model):
    return next((v for k, v in PRICES.items() if model and model.startswith(k)), (0, 0))


BATCH_DISCOUNT = 0.5   # Message Batches: tokens at half list price; the search fee is not discounted


def record_usage(model, inp, out, searched, search_calls, provider, token_mult=1.0):
    """Update global SPEND and return this call's own (input, output, usd).
    Search fee: Anthropic and OpenAI bill per search CALL (a prompt may search several
    times); Gemini grounding bills once per prompt. SPEND["searches"] counts billed units.
    token_mult scales the TOKEN cost only (BATCH_DISCOUNT for batch results)."""
    p = _price(model)
    usd = (inp * p[0] / 1e6 + out * p[1] / 1e6) * token_mult
    if searched:
        units = 1 if provider == "gemini" else max(1, int(search_calls or 0))
        usd += SEARCH_FEE.get(provider, 0) / 1000 * units
        SPEND["searches"] += units
    SPEND["input"] += inp
    SPEND["output"] += out
    SPEND["usd"] += usd
    SPEND["calls"] += 1
    return inp, out, round(usd, 6)


def check_budget():
    if SPEND["limit_usd"] and SPEND["usd"] >= SPEND["limit_usd"]:
        raise BudgetExceeded(f"spend ${SPEND['usd']:.2f} exceeds --budget-usd {SPEND['limit_usd']}")


def post_json(url, headers, body, timeout=300):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "user-agent": "belief-study/1.0",
                 "cf-aig-authorization": f"Bearer {env('CF_AIG_TOKEN')}",
                 "cf-skip-cache": "true", "cf-aig-skip-cache": "true", **headers},
        method="POST")
    started = time.time()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp), round(time.time() - started, 2)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                msg = e.read().decode(errors="ignore")
                m = re.search(r"retry in ([\d.]+)s", msg, re.I)
                wait = min(float(m.group(1)) + 1, 120) if m else 60
                print(f"    429 — waiting {wait:.0f}s, attempt {attempt + 2}/3", file=sys.stderr, flush=True)
                time.sleep(wait)
                continue
            if e.code in (500, 502, 503, 504) and attempt < 2:
                print(f"    {e.code} — retrying in {3 * (attempt + 1)}s", file=sys.stderr, flush=True)
                time.sleep(3 * (attempt + 1))
                continue
            try:
                detail = json.loads(e.read().decode()).get("error", {}).get("message", "")
            except Exception:
                detail = ""
            raise RuntimeError(f"HTTP {e.code} from {url.split('/v1')[0]}: {detail or e.reason}") from None
        except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
            # a Claude turn with search + thinking can run past 3 minutes; a timeout is retryable
            if attempt == 2:
                raise RuntimeError(f"{type(e).__name__} after {attempt + 1} attempts: {e}") from None
            print(f"    {type(e).__name__} — retrying in {5 * (attempt + 1)}s", file=sys.stderr, flush=True)
            time.sleep(5 * (attempt + 1))


def _get(url, headers, timeout, gateway=True):
    """GET with the same retry shape as post_json. The gateway auth header is sent by default;
    it is harmless on api.anthropic.com (results_url points there directly, not at the gateway)."""
    hdrs = {"user-agent": "belief-study/1.0", **headers}
    if gateway:
        hdrs["cf-aig-authorization"] = f"Bearer {env('CF_AIG_TOKEN')}"
    req = urllib.request.Request(url, headers=hdrs, method="GET")
    # GET is only used for batch polling and result fetching, so a lost network connection (DNS failure,
    # laptop asleep, wifi drop) must wait, not crash: the batch keeps running server-side and nothing is
    # lost by waiting. 2026-09-23: both runners died on "nodename nor servname provided" after 3 tries.
    # Up to GET_MAX_WAIT_S of retries at 60 s spacing before giving up.
    waited = 0
    attempt = 0
    while True:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                attempt += 1
                time.sleep(10 * attempt)
                continue
            raise RuntimeError(f"HTTP {e.code} GET {url.split('/v1')[0]}: {e.reason}") from None
        except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
            if waited >= GET_MAX_WAIT_S:
                raise RuntimeError(f"{type(e).__name__} after waiting {waited}s: {e}") from None
            print(f"    {type(e).__name__} — network unavailable? waiting 60s (waited {waited}s so far)", file=sys.stderr, flush=True)
            time.sleep(60)
            waited += 60


GET_MAX_WAIT_S = 6 * 3600  # give a dropped network up to 6 hours to come back before a poll gives up


def get_json(url, headers, timeout=60):
    return json.loads(_get(url, headers, timeout))


def get_lines(url, headers, timeout=300):
    """Fetch a JSONL body -> list of non-empty lines."""
    return [ln for ln in _get(url, headers, timeout).splitlines() if ln.strip()]


def _union_len(spans):
    total, cur = 0, None
    for a, b in sorted(spans):
        if cur is None or a > cur[1]:
            if cur:
                total += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    if cur:
        total += cur[1] - cur[0]
    return total


def source_mix(searched, search_calls, grounded_chars, total_chars):
    """memory = no search; mixed = searched but <half cited; web = >=half cited."""
    share = round(min(1.0, max(0.0, grounded_chars / total_chars)), 3) if total_chars else 0.0
    label = "memory" if not searched else ("web" if share >= 0.5 else "mixed")
    return {"searched": bool(searched), "search_calls": int(search_calls),
            "grounded_share": share, "source": label}


# --- callers: each returns a dict with text, model_reported, finish, truncated,
#     usage_in/out/usd, and the source_mix fields ---

def anthropic_headers():
    return {"x-api-key": env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}


def anthropic_body(messages, max_tokens):
    """The exact request body the live caller sends; batch items reuse it as `params`."""
    return {"model": MODELS["anthropic"], "max_tokens": max_tokens + 2000, "messages": messages,
            "thinking": {"type": "adaptive"},
            "tools": [{"type": "web_search_20260209", "name": "web_search"}]}


def anthropic_source_mix(content, usage=None):
    # web_search_20260209+ runs searches through dynamic filtering (code execution), which can
    # NEST the server_tool_use blocks; usage.server_tool_use.web_search_requests is authoritative.
    calls = max(sum(1 for b in content if b.get("type") == "server_tool_use"),
                int(((usage or {}).get("server_tool_use") or {}).get("web_search_requests", 0) or 0))
    searched = calls > 0 or any(b.get("type") == "web_search_tool_result" for b in content)
    texts = [b for b in content if b.get("type") == "text"]
    grounded = sum(len(b.get("text", "")) for b in texts if b.get("citations"))
    return source_mix(searched, calls, grounded, sum(len(b.get("text", "")) for b in texts))


def parse_anthropic_message(data, latency=None, token_mult=1.0):
    """A Messages-API `message` object (live response or a batch result's `message`) ->
    the res dict run.py writes: response, model_reported, latency, finish_reason, truncated,
    searched, search_calls, grounded_share, source, usage_in, usage_out, est_usd.
    Records usage in SPEND (token_mult=BATCH_DISCOUNT for batch results)."""
    model = MODELS["anthropic"]
    content = data.get("content", [])
    text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
    u = data.get("usage", {})
    mix = anthropic_source_mix(content, u)
    inp, out, usd = record_usage(data.get("model", model), u.get("input_tokens", 0),
                                 u.get("output_tokens", 0), mix["searched"], mix["search_calls"],
                                 "anthropic", token_mult)
    return _pack(text, data.get("model", model), latency, data.get("stop_reason"), inp, out, usd, mix)


def chat_anthropic(messages, max_tokens):
    data, latency = post_json(f"{env('ANTHROPIC_BASE_URL')}/v1/messages", anthropic_headers(),
                              anthropic_body(messages, max_tokens))
    return parse_anthropic_message(data, latency)


# --- Anthropic Message Batches (run.py --batch) ---

def create_batch(requests):
    """requests: [{"custom_id", "params"}] -> batch id. POST through the gateway."""
    data, _ = post_json(f"{env('ANTHROPIC_BASE_URL')}/v1/messages/batches", anthropic_headers(),
                        {"requests": requests}, timeout=300)
    return data["id"]


def poll_batch(batch_id, every=60, log=print):
    """Poll GET .../batches/{id} until processing_status == "ended"; returns the status object."""
    base = env("ANTHROPIC_BASE_URL")
    while True:
        st = get_json(f"{base}/v1/messages/batches/{batch_id}", anthropic_headers())
        log(f"    {batch_id} {st.get('processing_status')}: {st.get('request_counts', {})}")
        if st.get("processing_status") == "ended":
            return st
        time.sleep(every)


def fetch_batch_results(status):
    """results_url JSONL -> {custom_id: result} where result is
    {"type": "succeeded", "message": {...}} or an errored/expired/canceled result."""
    lines = get_lines(status["results_url"], anthropic_headers())
    out = {}
    for ln in lines:
        r = json.loads(ln)
        out[r["custom_id"]] = r["result"]
    return out


def openai_body(messages, max_tokens):
    """The exact Responses-API body the live caller sends; batch lines reuse it as `body`."""
    return {"model": MODELS["openai"], "input": messages, "tools": [{"type": "web_search"}],
            "max_output_tokens": max_tokens + 2000,
            **({"reasoning": OPENAI_REASONING} if OPENAI_REASONING else {})}


def parse_openai_response(data, latency=None, token_mult=1.0):
    """A Responses-API response object (live, or a batch result's response.body) -> res dict."""
    model = MODELS["openai"]
    items = data.get("output", [])
    parts = [c for it in items if it.get("type") == "message"
             for c in it.get("content", []) if c.get("type") == "output_text"]
    text = "".join(c.get("text", "") for c in parts)
    calls = sum(1 for it in items if it.get("type") == "web_search_call")
    spans, offset = [], 0
    for c in parts:
        for a in c.get("annotations", []):
            if a.get("type") == "url_citation" and a.get("start_index") is not None:
                spans.append((offset + a["start_index"], offset + a["end_index"]))
        offset += len(c.get("text", ""))
    mix = source_mix(calls > 0, calls, _union_len(spans), len(text))
    u = data.get("usage", {})
    inp, out, usd = record_usage(data.get("model", model), u.get("input_tokens", 0),
                                 u.get("output_tokens", 0), mix["searched"], mix["search_calls"],
                                 "openai", token_mult)
    finish = (data.get("incomplete_details") or {}).get("reason") or data.get("status")
    return _pack(text, data.get("model", model), latency, finish, inp, out, usd, mix)


def chat_openai(messages, max_tokens):
    data, latency = post_json(
        f"{env('OPENAI_BASE_URL')}/responses", {"Authorization": f"Bearer {env('OPENAI_API_KEY')}"},
        openai_body(messages, max_tokens))
    return parse_openai_response(data, latency)


def gemini_body(messages, max_tokens):
    """The exact generateContent body the live caller sends; batch items reuse it as `request`."""
    contents = [{"role": "user" if m["role"] == "user" else "model",
                 "parts": [{"text": m["content"]}]} for m in messages]
    return {"contents": contents,
            "generationConfig": {"maxOutputTokens": max_tokens + GEMINI_THINKING,
                                 "thinkingConfig": {"thinkingLevel": GEMINI_THINKING_LEVEL}},
            "tools": [{"google_search": {}}]}


def parse_gemini_response(data, latency=None, token_mult=1.0):
    """A generateContent response (live, or a batch inlinedResponses[].response) -> res dict."""
    model = MODELS["gemini"]
    cand = data["candidates"][0]
    parts = cand["content"].get("parts", [])
    text = "".join(p.get("text", "") for p in parts)
    gm = cand.get("groundingMetadata") or {}
    # groundingSupports segment offsets are UTF-8 BYTE offsets, so the denominator is bytes.
    spans = [(sp["segment"].get("startIndex", 0), sp["segment"].get("endIndex", 0))
             for sp in gm.get("groundingSupports", []) if sp.get("segment")]
    mix = source_mix(bool(gm.get("webSearchQueries") or gm.get("groundingChunks")),
                     len(gm.get("webSearchQueries", [])), _union_len(spans), len(text.encode("utf-8")))
    u = data.get("usageMetadata", {})
    inp, out, usd = record_usage(data.get("modelVersion", model), u.get("promptTokenCount", 0),
                                 u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0),
                                 mix["searched"], mix["search_calls"], "gemini", token_mult)
    res = _pack(text, data.get("modelVersion", model), latency, cand.get("finishReason"), inp, out, usd, mix)
    res["route"] = "aistudio"   # batch rows; chat_gemini overwrites with the live route
    return res


def gemini_live_route(model):
    """(url, headers, route) for one live generateContent call.

    Route rule (the author's spend order, 2026-10-12): with GEMINI_VIA_VERTEX=1 a LIVE call goes to Vertex AI
    (paid by the Google free trial; list price, no batch discount) using VERTEX_API_KEY, VERTEX_PROJECT_ID and
    VERTEX_LOCATION (default "global"). Unset, it goes to AI Studio through the gateway exactly as before, so a
    rerun of the frozen study is unchanged. Batch jobs (gemini_create_batch and friends) always stay on AI Studio:
    half price there, and Vertex batch needs a Cloud Storage bucket the shared key cannot use. The published
    results were all collected on AI Studio.
    """
    if os.environ.get("GEMINI_VIA_VERTEX", "") == "1":
        loc = os.environ.get("VERTEX_LOCATION", "") or "global"
        # Opt-in: set VERTEX_BASE_URL to the Cloudflare AI Gateway's google-vertex-ai
        # route (plus CF_AIG_TOKEN) to get gateway spend tracking. Unset, calls go
        # direct to Google exactly as before — frozen-study reruns are unchanged.
        base = os.environ.get("VERTEX_BASE_URL", "") or "https://aiplatform.googleapis.com"
        url = (f"{base}/v1/projects/{env('VERTEX_PROJECT_ID')}/locations/{loc}"
               f"/publishers/google/models/{model}:generateContent")
        headers = {"x-goog-api-key": env("VERTEX_API_KEY")}
        if "gateway.ai.cloudflare.com" in base and os.environ.get("CF_AIG_TOKEN"):
            headers["cf-aig-authorization"] = f"Bearer {os.environ['CF_AIG_TOKEN']}"
            headers["user-agent"] = "study-runner/1.0"  # CF bot protection 403s urllib's default UA
        return url, headers, "vertex"
    return (f"{env('GOOGLE_GEMINI_BASE_URL')}/v1beta/models/{model}:generateContent",
            {"x-goog-api-key": env("GEMINI_API_KEY")}, "aistudio")


def chat_gemini(messages, max_tokens):
    model = MODELS["gemini"]
    url, headers, route = gemini_live_route(model)
    data, latency = post_json(url, headers, gemini_body(messages, max_tokens))
    res = parse_gemini_response(data, latency)
    res["route"] = route   # recorded per answer so the collection route is on file
    return res


def _pack(text, model_reported, latency, finish, inp, out, usd, mix):
    return {"response": text.strip(), "model_reported": model_reported, "latency": latency,
            "finish_reason": finish, "truncated": finish in TRUNCATED,
            "usage_in": inp, "usage_out": out, "est_usd": usd, **mix}


CHATTERS = {"anthropic": chat_anthropic, "openai": chat_openai, "gemini": chat_gemini}


def throttled_call(provider, messages, max_tokens):
    """RPM throttle + budget check, then one call. Raises BudgetExceeded before spending."""
    if _RPM["limit"]:
        wait = 60.0 / _RPM["limit"] - (time.time() - _RPM["last"])
        if wait > 0:
            if wait > 5:
                print(f"    throttle: waiting {wait:.0f}s (--rpm {_RPM['limit']:g})", flush=True)
            time.sleep(wait)
    check_budget()
    try:
        return CHATTERS[provider](messages, max_tokens)
    finally:
        _RPM["last"] = time.time()


# =====================================================================================
# Batch layer (run.py --batch): one interface, three providers, all 50% off tokens.
#   batch_body(provider, messages, max_tokens) -> the per-item request body
#   batch_create(provider, items)              -> batch id     items: [{"custom_id", "body"}]
#   batch_poll(provider, batch_id, log)        -> terminal status object
#   batch_results(provider, status)            -> {custom_id: ("ok", res) | ("error", str)}
# Anthropic: Message Batches (results_url JSONL). OpenAI: Files API upload + /batches +
# output_file_id JSONL. Gemini: models/{m}:batchGenerateContent with inline requests, results
# inline on the finished operation. Search fees are never discounted.
# =====================================================================================

def post_multipart(url, headers, filename, content, fields):
    """Multipart upload (OpenAI Files API). content: bytes."""
    boundary = "----belief-study-" + str(int(time.time() * 1000))
    body = b""
    for k, v in fields.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
             f"Content-Type: application/jsonl\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"content-type": f"multipart/form-data; boundary={boundary}", "user-agent": "belief-study/1.0",
                 "cf-aig-authorization": f"Bearer {env('CF_AIG_TOKEN')}", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} upload {url}: {e.read().decode(errors='ignore')[:300]}") from None


def _openai_headers():
    return {"Authorization": f"Bearer {env('OPENAI_API_KEY')}"}


def openai_create_batch(items):
    """items: [{"custom_id", "body"}] -> batch id. JSONL upload (purpose=batch), then /batches."""
    lines = "\n".join(json.dumps({"custom_id": it["custom_id"], "method": "POST",
                                  "url": "/v1/responses", "body": it["body"]}) for it in items) + "\n"
    f = post_multipart(f"{env('OPENAI_BASE_URL')}/files", _openai_headers(), "requests.jsonl",
                       lines.encode(), {"purpose": "batch"})
    data, _ = post_json(f"{env('OPENAI_BASE_URL')}/batches", _openai_headers(),
                        {"input_file_id": f["id"], "endpoint": "/v1/responses", "completion_window": "24h"},
                        timeout=300)
    return data["id"]


def openai_poll_batch(batch_id, every=60, log=print):
    base = env("OPENAI_BASE_URL")
    while True:
        st = get_json(f"{base}/batches/{batch_id}", _openai_headers())
        log(f"    {batch_id} {st.get('status')}: {st.get('request_counts', {})}")
        if st.get("status") in ("completed", "failed", "expired", "cancelled"):
            return st
        time.sleep(every)


def openai_fetch_batch_results(status):
    """output_file_id (+ error_file_id) JSONL -> {custom_id: {"response": {...}} | {"error": {...}}}"""
    # 2026-09-23: the Cloudflare AI Gateway returns 403 (error 1010) / 404 for /files/{id}/content, so the
    # batch results file is fetched straight from api.openai.com with the study key. Submission still
    # goes through the gateway (that path works and is what the spend logging sees).
    base = "https://api.openai.com/v1"
    hdrs = {"Authorization": f"Bearer {env('OPENAI_API_KEY')}"}
    out = {}
    for key in ("output_file_id", "error_file_id"):
        fid = status.get(key)
        if not fid:
            continue
        for ln in get_lines(f"{base}/files/{fid}/content", hdrs):
            r = json.loads(ln)
            out[r["custom_id"]] = r
    return out


def _gemini_headers():
    return {"x-goog-api-key": env("GEMINI_API_KEY")}


def gemini_create_batch(items):
    """items: [{"custom_id", "body"}] -> batch name ("batches/..."). Inline requests, metadata.key = custom_id."""
    body = {"batch": {"display_name": f"belief-study-{int(time.time())}",
                      "input_config": {"requests": {"requests": [
                          {"request": it["body"], "metadata": {"key": it["custom_id"]}} for it in items]}}}}
    data, _ = post_json(f"{env('GOOGLE_GEMINI_BASE_URL')}/v1beta/models/{MODELS['gemini']}:batchGenerateContent",
                        _gemini_headers(), body, timeout=300)
    return data["name"]


def _gemini_state(st):
    return (st.get("metadata") or {}).get("state") or st.get("state") or ""


def gemini_poll_batch(name, every=60, log=print):
    base = env("GOOGLE_GEMINI_BASE_URL")
    while True:
        st = get_json(f"{base}/v1beta/{name}", _gemini_headers())
        state = _gemini_state(st)
        log(f"    {name} {state}")
        if st.get("done") or any(state.endswith(x) for x in ("SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED")):
            return st
        time.sleep(every)


def gemini_fetch_batch_results(status):
    """finished operation -> {key: {"response": {...}} | {"error": {...}}}"""
    resp = status.get("response") or {}
    inl = resp.get("inlinedResponses") or {}
    items = inl.get("inlinedResponses") if isinstance(inl, dict) else inl
    out = {}
    for r in items or []:
        key = (r.get("metadata") or {}).get("key")
        if key:
            out[key] = r
    return out


def batch_body(provider, messages, max_tokens):
    return {"anthropic": anthropic_body, "openai": openai_body, "gemini": gemini_body}[provider](messages, max_tokens)


def batch_create(provider, items):
    if provider == "anthropic":
        return create_batch([{"custom_id": it["custom_id"], "params": it["body"]} for it in items])
    return {"openai": openai_create_batch, "gemini": gemini_create_batch}[provider](items)


def batch_poll(provider, batch_id, log=print):
    return {"anthropic": poll_batch, "openai": openai_poll_batch, "gemini": gemini_poll_batch}[provider](batch_id, log=log)


def batch_results(provider, status):
    """-> {custom_id: ("ok", res) | ("error", message)}; usage recorded at BATCH_DISCOUNT."""
    out = {}
    if provider == "anthropic":
        for cid, res in fetch_batch_results(status).items():
            if res.get("type") == "succeeded":
                out[cid] = ("ok", parse_anthropic_message(res["message"], token_mult=BATCH_DISCOUNT))
            else:
                out[cid] = ("error", json.dumps(res)[:300])
    elif provider == "openai":
        for cid, r in openai_fetch_batch_results(status).items():
            resp = r.get("response") or {}
            if r.get("error") or resp.get("status_code", 200) != 200:
                out[cid] = ("error", json.dumps(r.get("error") or resp.get("body"))[:300])
            else:
                out[cid] = ("ok", parse_openai_response(resp["body"], token_mult=BATCH_DISCOUNT))
    elif provider == "gemini":
        for cid, r in gemini_fetch_batch_results(status).items():
            if r.get("error") or not r.get("response"):
                out[cid] = ("error", json.dumps(r.get("error") or r)[:300])
            else:
                try:
                    out[cid] = ("ok", parse_gemini_response(r["response"], token_mult=BATCH_DISCOUNT))
                except (KeyError, IndexError) as e:
                    out[cid] = ("error", f"unparseable gemini result: {e}")
    return out
