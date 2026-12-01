#!/usr/bin/env python3
"""Answer-length stress test: does any provider cut off a study-shaped answer, and is the cut detected?

    source ~/.zshrc && python3 runner/stress_length.py            # 3 natural + 1 forced-long per provider (~$3 cap)

Per provider: three reruns of a real study wording at the study budget (what the pilot sends),
then one call that asks for an exhaustive answer to push past the cap on purpose. Reports
finish reason, output tokens, chars, whether the runner flagged it truncated, and the last
words. The forced-long call SHOULD come back truncated on every provider; if a provider
returns a clean finish reason on a visibly cut answer, the detection is broken for it.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import providers as P  # noqa: E402

NATURAL = "best crm for a 30-person b2b saas startup"
FORCED = ("Write an exhaustive, extremely detailed buyer's guide to the 15 best CRMs for a 30-person B2B SaaS "
          "startup. For every one of the 15, give at least 200 words covering pricing tiers, integrations, "
          "reporting, automation, mobile, support, and three pros and three cons. Then a full ranking with reasons. "
          "Do not summarise or shorten; be as long as possible.")
MAX_TOKENS = 2000


def call(prov, prompt, label):
    try:
        r = P.throttled_call(prov, [{"role": "user", "content": prompt}], MAX_TOKENS)
        end = r["response"].strip()[-50:].replace("\n", " ")
        print(f"  {prov:9s} {label:8s} finish={str(r['finish_reason']):12s} truncated={r['truncated']!s:5s} "
              f"out={r['usage_out']:5d} chars={len(r['response']):5d} searched={r['searched']!s:5s} ${r['est_usd']:.3f}  …{end!r}")
    except Exception as e:
        print(f"  {prov:9s} {label:8s} ERROR {str(e)[:160]}")


def main():
    P.SPEND["limit_usd"] = 3.00
    P.load_dotenv()
    for prov in P.CHATTERS:
        for i in range(1, 4):
            call(prov, NATURAL, f"natural{i}")
        call(prov, FORCED, "forced")
    print(f"total ${P.SPEND['usd']:.3f} across {P.SPEND['calls']} calls")


if __name__ == "__main__":
    main()
