#!/usr/bin/env python3
"""Study preflight: one tiny search-on call per provider through the STUDY'S OWN keys.

    source ~/.zshrc && python3 runner/preflight.py          # tiny call per provider
    source ~/.zshrc && python3 runner/preflight.py --full   # a real wording at the study answer budget; checks nothing is cut off

Uses the exact request shapes the runner sends (search tool attached, adaptive/fixed
thinking, gateway headers) so a wrong key, an unpaid project, a retired model id or a
changed tool schema shows up here for about a cent per provider, not mid-pilot.
Hard-capped at $0.25 via the same budget gate the runner uses.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import providers as P  # noqa: E402

PROMPT = [{"role": "user", "content": "In one short sentence: what year is it, per a quick web search?"}]
# --full: a real study wording at the study's answer budget, to catch the 2026-09-03 failure
# (Gemini cut 13 of 13 answers at a 500-token cap) on every provider before the pilot.
FULL_PROMPT = [{"role": "user", "content": "best crm for a 30-person b2b saas startup"}]
FULL_MAX_TOKENS = 2000


def main():
    full = "--full" in sys.argv
    P.SPEND["limit_usd"] = 0.60 if full else 0.25
    prompt, max_tokens = (FULL_PROMPT, FULL_MAX_TOKENS) if full else (PROMPT, 64)
    keys = P.load_dotenv()
    print(f"study .env keys loaded: {sorted(keys) or 'NONE (falling back to shell keys!)'}")
    ok = True
    for prov, fn in P.CHATTERS.items():
        try:
            r = P.throttled_call(prov, prompt, max_tokens)
            status = "OK " if r["response"] and not r["truncated"] else "WEAK"
            end = r["response"].strip()[-60:].replace("\n", " ")
            print(f"  {status} {prov:9s} {r['model_reported']:24s} searched={r['searched']!s:5s} "
                  f"finish={r['finish_reason']} out={r['usage_out']} chars={len(r['response'])} ${r['est_usd']:.4f}"
                  + (f"  ends: …{end!r}" if full else f"  {r['response'][:70]!r}"))
            ok &= status == "OK "
        except SystemExit as e:
            print(f"  BLOCKED {prov:9s} {e}"); ok = False
        except Exception as e:
            print(f"  BLOCKED {prov:9s} {str(e)[:220]}"); ok = False
    print(f"total ${P.SPEND['usd']:.4f} across {P.SPEND['calls']} calls")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
