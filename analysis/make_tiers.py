#!/usr/bin/env python3
"""Prominence tiers for every brand in the union, following the five-tier ladder of Jack et al.
2605.27439 §3.1 (L1 category leaders ... L5 regional players) but sourced from account-free, terms-clean
public data (STUDY.md 2026-09-29):

  * G2 category pages (data/tiers/g2_listings.json): the first page of listings, 15 products per
    category, read once per category in a browser. The in-category review count is the awareness
    signal G2's own Grid uses as "market presence".
  * Wikidata / Wikipedia (data/tiers/wikidata.json, CC0 via the public API): number of Wikipedia
    language editions (sitelinks), employees, headquarters country, official website.
  * Tranco (data/tiers/tranco/top-1m.csv, tranco-list.eu, free research ranking that averages Cisco
    Umbrella, Majestic, Farsight, Chrome UX Report and Cloudflare Radar over 30 days): the rank of the
    company's domain, the web-traffic footprint. Domain from Wikidata's official website, else a
    manual table (DOMAIN_OVERRIDE), else a <name>.com guess accepted only if present in Tranco.

    python3 analysis/make_tiers.py        # -> data/tiers/tiers.json + data/tiers/tiers_review.md

Rule, applied per brand at company level (the alias table's level), using the G2 category of the
situation(s) the brand was named in:
  L1  G2 rank <= 3 in that category with >= 500 reviews, or rank <= 5 with >= 1,000 reviews
  L2  G2 listed (rank <= 15) with >= 300 reviews, or Tranco rank <= 20,000, or Wikipedia sitelinks >= 10, or employees >= 1,000
  L3  G2 listed with >= 50 reviews, or Tranco rank <= 200,000, or sitelinks >= 3, or employees >= 100
  L4  everything else that is a vendor (specialist / early-stage / thin public footprint)
  L5  would be L4 and headquartered outside the United States (regional player)
  OOC platforms, generic productivity tools, channels, and vendors from another category named in a
      supporting role (manual list; reported apart, never inside L1-L5)
  U   open-source projects or generic phrases, not a vendor (manual list)
OVERRIDE is the only place for judgment, each entry with its reason.
REPORTING (decided 2026-09-29 with Dhruv, before unblinding): three tiers, `band` = leaders (L1) / established (L2+L3)
/ longtail (L4+L5). The five-rung label is kept per brand only to document how the collapse maps onto 2605.27439. Name list only; no pick or
mention count is read. The earlier list-based draft is kept as make_tiers_draft.py for comparison.
"""
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "extract"))
from common import canon_name, apply_alias  # noqa: E402

def c(n): return apply_alias(canon_name(n))

brands = json.loads((ROOT / "data" / "tiers" / "brands_to_tag.json").read_text())
g2 = json.loads((ROOT / "data" / "tiers" / "g2_listings.json").read_text())
wd_path = ROOT / "data" / "tiers" / "wikidata.json"
wd = json.loads(wd_path.read_text()) if wd_path.exists() else {}
def _load(name):
    q = ROOT / "data" / "tiers" / name; return json.loads(q.read_text()) if q.exists() else {}
HN = _load("hn.json"); PH = _load("producthunt.json")   # sensitivity signals, shown in the review, not tier inputs

# ---- Tranco (research top-1M domain ranking, tranco-list.eu, free): web awareness footprint ------------
import re
tranco_path = ROOT / "data" / "tiers" / "tranco" / "top-1m.csv"
TRANCO = {}
if tranco_path.exists():
    for line in tranco_path.read_text().splitlines():
        rank, dom = line.split(",", 1); TRANCO[dom] = int(rank)
DOMAIN_OVERRIDE = {"close": "close.com", "front": "front.com", "cake": "cakeequity.com", "mode": "mode.com", "count": "count.co",
    "hex": "hex.tech", "default": "default.com", "evidence": "evidence.dev", "plane": "plane.so", "linear": "linear.app",
    "loops": "loops.so", "folk": "folk.app", "warp": "joinwarp.com", "atlas": "atlashxm.com", "arc": "arc.dev", "remote": "remote.com",
    "kit": "kit.com", "make": "make.com", "split": "split.io", "harness": "harness.io", "monday": "monday.com", "zoho": "zoho.com",
    "bill": "bill.com", "ramp": "ramp.com", "brex": "brex.com", "rho": "rho.co", "mercury": "mercury.com", "slash": "slash.com",
    "mesh": "meshpayments.com", "zeni": "zeni.ai", "aspire": "aspireapp.com", "pleo": "pleo.io", "otter": "otter.ai", "fathom": "fathom.video",
    "grain": "grain.com", "granola": "granola.ai", "claap": "claap.io", "fellow": "fellow.app", "laxis": "laxis.com", "plaud": "plaud.ai",
    "readai": "read.ai", "sybill": "sybill.ai", "tactiq": "tactiq.io", "vibe": "vibe.us", "coffee": "getcoffee.com", "chorus": "chorus.ai",
    "gong": "gong.io", "clari": "clari.com", "avoma": "avoma.com", "fireflies": "fireflies.ai", "tldv": "tldv.io", "dialpad": "dialpad.com",
    "aircall": "aircall.io", "statsig": "statsig.com", "posthog": "posthog.com", "unleash": "getunleash.io", "flagsmith": "flagsmith.com",
    "growthbook": "growthbook.io", "flipt": "flipt.io", "devcycle": "devcycle.com", "eppo": "geteppo.com", "schematic": "schematichq.com",
    "helpscout": "helpscout.com", "hiver": "hiverhq.com", "missive": "missiveapp.com", "gorgias": "gorgias.com", "crisp": "crisp.chat",
    "chatwoot": "chatwoot.com", "intercom": "intercom.com", "zendesk": "zendesk.com", "freshdesk": "freshworks.com", "freshworks": "freshworks.com",
    "shortcut": "shortcut.com", "height": "height.app", "taiga": "taiga.io", "canny": "canny.io", "aha": "aha.io", "productboard": "productboard.com",
    "youtrack": "jetbrains.com", "backlog": "nulab.com", "jira": "atlassian.com", "trello": "trello.com", "confluence": "atlassian.com",
    "bitbucket": "bitbucket.org", "github": "github.com", "gitlab": "gitlab.com", "codeberg": "codeberg.org", "sourcehut": "sr.ht",
    "gitea": "gitea.com", "forgejo": "forgejo.org", "gogs": "gogs.io", "circleci": "circleci.com", "azuredevops": "azure.microsoft.com",
    "awscodecommit": "aws.amazon.com", "redshift": "aws.amazon.com", "athena": "aws.amazon.com", "awsathena": "aws.amazon.com",
    "amazonses": "aws.amazon.com", "awsappconfig": "aws.amazon.com", "awsparameterstore": "aws.amazon.com", "awsrds": "aws.amazon.com",
    "bigquery": "cloud.google.com", "googlecloudplatform": "cloud.google.com", "gcpfeatureflags": "cloud.google.com", "firebase": "firebase.google.com",
    "lookerstudio": "lookerstudio.google.com", "looker": "cloud.google.com", "googleanalytics": "analytics.google.com",
    "googleoptimize": "google.com", "googleplay": "play.google.com", "googleworkspace": "workspace.google.com", "googledocs": "docs.google.com",
    "googlesheets": "sheets.google.com", "gmail": "mail.google.com", "googlechat": "chat.google.com", "googlegroups": "groups.google.com",
    "googlecollaborativeinbox": "groups.google.com", "googlevoice": "voice.google.com", "powerbi": "microsoft.com", "fabric": "microsoft.com",
    "synapse": "microsoft.com", "azure": "azure.microsoft.com", "microsoft": "microsoft.com", "microsoft365": "microsoft.com",
    "microsoftteams": "microsoft.com", "excel": "microsoft.com", "msproject": "microsoft.com", "microsofttodo": "microsoft.com",
    "outlook": "microsoft.com", "microsoftclarity": "clarity.microsoft.com", "microsoftdynamics365": "microsoft.com", "powerautomate": "microsoft.com",
    "appstore": "apple.com", "appstoreconnect": "apple.com", "testflight": "apple.com", "preview": "apple.com", "adobeacrobat": "adobe.com",
    "marketo": "adobe.com", "pardot": "salesforce.com", "salesforce": "salesforce.com", "tableau": "tableau.com", "eloqua": "oracle.com",
    "oracle": "oracle.com", "netsuite": "netsuite.com", "taleo": "oracle.com", "sap": "sap.com", "sapconcur": "concur.com", "concur": "concur.com",
    "sapariba": "sap.com", "sapsuccessfactors": "sap.com", "sageintacct": "sage.com", "quickbooks": "intuit.com", "mailchimp": "mailchimp.com",
    "stripe": "stripe.com", "adyen": "adyen.com", "braintree": "braintreepayments.com", "paddle": "paddle.com", "lemonsqueezy": "lemonsqueezy.com",
    "chargebee": "chargebee.com", "recurly": "recurly.com", "maxio": "maxio.com", "chargify": "maxio.com", "zuora": "zuora.com", "orb": "withorb.com",
    "metronome": "metronome.com", "lago": "getlago.com", "m3ter": "m3ter.com", "amberflo": "amberflo.io", "togai": "togai.com", "solvimon": "solvimon.com",
    "octane": "getoctane.io", "flexprice": "flexprice.io", "billsby": "billsby.com", "creem": "creem.io", "dodopayments": "dodopayments.com",
    "fungies": "fungies.io", "unibee": "unibee.dev", "zenskar": "zenskar.com", "ordway": "ordwaylabs.com", "billingplatform": "billingplatform.com",
    "baremetrics": "baremetrics.com", "chartmogul": "chartmogul.com", "profitwell": "paddle.com", "anrok": "anrok.com", "taxjar": "taxjar.com",
    "avalara": "avalara.com", "fastspring": "fastspring.com", "vanta": "vanta.com", "drata": "drata.com", "secureframe": "secureframe.com",
    "sprinto": "sprinto.com", "scrut": "scrut.io", "thoropass": "thoropass.com", "strikegraph": "strikegraph.com", "scytale": "scytale.ai",
    "oneleet": "oneleet.com", "compai": "trycomp.ai", "complyjet": "complyjet.com", "tugboatlogic": "onetrust.com", "jupiterone": "jupiterone.com",
    "safebase": "safebase.io", "cloudquery": "cloudquery.io", "steampipe": "steampipe.io", "1password": "1password.com", "bitwarden": "bitwarden.com",
    "lastpass": "lastpass.com", "keeper": "keepersecurity.com", "dashlane": "dashlane.com", "nordpass": "nordpass.com", "protonpass": "proton.me",
    "roboform": "roboform.com", "securden": "securden.com", "teampassword": "teampassword.com", "keepass": "keepass.info", "docusign": "docusign.com",
    "cloudflare": "cloudflare.com", "nginx": "nginx.org", "traefik": "traefik.io", "envoy": "envoyproxy.io",
    "pandadoc": "pandadoc.com", "dropboxsign": "hellosign.com", "jotformsign": "jotform.com", "signnow": "signnow.com", "onespansign": "onespan.com",
    "yousign": "yousign.com", "signeasy": "signeasy.com", "signwell": "signwell.com", "getaccept": "getaccept.com", "signaturely": "signaturely.com",
    "signrequest": "signrequest.com", "eversign": "xodo.com", "xodosign": "xodo.com", "boldsign": "boldsign.com", "dochub": "dochub.com",
    "smallpdf": "smallpdf.com", "foxit": "foxit.com", "documentesign": "documentesign.com", "ezsignly": "ezsignly.com", "esignaturesio": "esignatures.io",
    "carta": "carta.com", "pulley": "pulley.com", "ledgy": "ledgy.com", "qapita": "qapita.com", "fidelityprivateshares": "fidelityprivateshares.com",
    "ltseequity": "ltse.com", "vestd": "vestd.com", "seedlegals": "seedlegals.com", "capdesk": "capdesk.com", "capbase": "capbase.com",
    "capboard": "capboard.io", "eqvista": "eqvista.com", "gustequitymanagement": "gust.com", "optionimpact": "optionimpact.com", "mantle": "withmantle.com",
    "angellist": "angellist.com", "shareworks": "morganstanley.com", "pave": "pave.com", "radford": "aon.com", "secfi": "secfi.com", "equityzen": "equityzen.com",
    "gusto": "gusto.com", "rippling": "rippling.com", "deel": "deel.com", "oyster": "oysterhr.com", "multiplier": "usemultiplier.com", "gp": "globalization-partners.com", "globalizationpartners": "globalization-partners.com", "weflow": "getweflow.com",
    "papayaglobal": "papayaglobal.com", "velocityglobal": "velocityglobal.com", "velocity": "velocityglobal.com", "pebl": "pebl.com", "safeguardglobal": "safeguardglobal.com", "remofirst": "remofirst.com",
    "payoneer": "payoneer.com", "skuad": "skuad.io", "boundless": "boundlesshq.com", "borderless": "hireborderless.com", "bridgein": "bridgein.pt",
    "cxc": "cxcglobal.com", "eurodev": "eurodev.com", "lano": "lano.io", "leap29": "leap29.com", "mercans": "mercans.com", "playroll": "playroll.com",
    "portuger": "portuger.pt", "remotepeople": "remotepeople.com", "remotelytalents": "remotelytalents.com", "transformify": "transformify.org",
    "workmotion": "workmotion.com", "adp": "adp.com", "paychex": "paychex.com", "paycom": "paycom.com", "trinet": "trinet.com", "justworks": "justworks.com",
    "onpay": "onpay.com", "patriot": "patriotsoftware.com", "homebase": "joinhomebase.com", "wavepayroll": "waveapps.com", "payroll4free": "payroll4free.com",
    "squarepayroll": "squareup.com", "greenhouse": "greenhouse.com", "lever": "lever.co", "ashby": "ashbyhq.com", "workable": "workable.com",
    "jazzhr": "jazzhr.com", "breezy": "breezy.hr", "bamboohr": "bamboohr.com", "paylocity": "paylocity.com", "workday": "workday.com",
    "icims": "icims.com", "smartrecruiters": "smartrecruiters.com", "teamtailor": "teamtailor.com", "recruitee": "recruitee.com", "manatal": "manatal.com",
    "pinpoint": "pinpointhq.com", "gem": "gem.com", "goodtime": "goodtime.io", "dover": "dover.com", "factorial": "factorialhr.com", "gohire": "gohire.io",
    "join": "join.com", "jugglehire": "jugglehire.com", "freshteam": "freshworks.com", "hackerrank": "hackerrank.com", "testgorilla": "testgorilla.com",
    "sparkhire": "sparkhire.com", "checkr": "checkr.com", "indeed": "indeed.com", "ziprecruiter": "ziprecruiter.com", "linkedin": "linkedin.com",
    "wellfound": "wellfound.com", "otta": "otta.com", "hired": "hired.com", "builtin": "builtin.com", "amplitude": "amplitude.com", "mixpanel": "mixpanel.com",
    "pendo": "pendo.io", "heap": "heap.io", "logrocket": "logrocket.com", "fullstory": "fullstory.com", "contentsquare": "contentsquare.com",
    "glassbox": "glassbox.com", "quantummetric": "quantummetric.com", "mouseflow": "mouseflow.com", "smartlook": "smartlook.com", "crazyegg": "crazyegg.com",
    "luckyorange": "luckyorange.com", "vwo": "vwo.com", "hotjar": "hotjar.com", "userpilot": "userpilot.com", "uxcam": "uxcam.com", "openreplay": "openreplay.com",
    "highlight": "highlight.io", "sessionstack": "sessionstack.com", "zuko": "zuko.io", "userberry": "userberry.com", "juneso": "june.so",
    "plausible": "plausible.io", "simpleanalytics": "simpleanalytics.com", "umami": "umami.is", "snowplow": "snowplow.io", "segment": "segment.com",
    "rudderstack": "rudderstack.com", "census": "getcensus.com", "hightouch": "hightouch.com", "typeform": "typeform.com", "qualaroo": "qualaroo.com",
    "survicate": "survicate.com", "lyssna": "lyssna.com", "usertesting": "usertesting.com", "maze": "maze.co", "sprig": "sprig.com",
    "braze": "braze.com", "onesignal": "onesignal.com", "customerio": "customer.io", "iterable": "iterable.com", "clevertap": "clevertap.com",
    "moengage": "moengage.com", "airship": "airship.com", "brevo": "brevo.com", "mailerlite": "mailerlite.com", "convertkit": "kit.com",
    "omnisend": "omnisend.com", "drip": "drip.com", "keap": "keap.com", "engagebay": "engagebay.com", "insiderone": "useinsider.com",
    "klaviyo": "klaviyo.com", "activecampaign": "activecampaign.com", "hubspot": "hubspot.com", "pipedrive": "pipedrive.com", "attio": "attio.com",
    "copper": "copper.com", "insightly": "insightly.com", "creatio": "creatio.com", "sugarcrm": "sugarcrm.com", "freshsales": "freshworks.com",
    "bitrix24": "bitrix24.com", "breakcold": "breakcold.com", "salesflare": "salesflare.com", "streak": "streak.com", "pipelinecrm": "pipelinecrm.com",
    "superoffice": "superoffice.com", "doolittle": "doolittle.ai", "scratchpad": "scratchpad.com", "boostup": "boostup.ai", "dealhub": "dealhub.io",
    "proposify": "proposify.com", "zoominfo": "zoominfo.com", "apollo": "apollo.io", "clay": "clay.com", "clearbit": "clearbit.com",
    "cognism": "cognism.com", "bombora": "bombora.com", "6sense": "6sense.com", "demandbase": "demandbase.com", "leadfeeder": "leadfeeder.com",
    "leandata": "leandata.com", "qualified": "qualified.com", "drift": "drift.com", "chilipiper": "chilipiper.com", "lemlist": "lemlist.com",
    "instantly": "instantly.ai", "kixie": "kixie.com", "11x": "11x.ai", "artisan": "artisan.co", "salesloft": "salesloft.com", "outreach": "outreach.io",
    "gainsight": "gainsight.com", "sendgrid": "sendgrid.com", "postmark": "postmarkapp.com", "resend": "resend.com", "knock": "knock.app",
    "courier": "courier.com", "novu": "novu.co", "suprsend": "suprsend.com", "pushwoosh": "pushwoosh.com", "pushengage": "pushengage.com",
    "emailoctopus": "emailoctopus.com", "sendpulse": "sendpulse.com", "wisepops": "wisepops.com", "maestra": "maestra.ai", "twilio": "twilio.com",
    "datadog": "datadoghq.com", "newrelic": "newrelic.com", "sentry": "sentry.io", "grafana": "grafana.com", "loki": "grafana.com", "bugsnag": "bugsnag.com",
    "rollbar": "rollbar.com", "snyk": "snyk.io", "dependabot": "github.com", "okta": "okta.com", "jamf": "jamf.com", "kandji": "kandji.io",
    "fleetsmith": "apple.com", "kolide": "kolide.com", "jumpcloud": "jumpcloud.com", "cobalt": "cobalt.io", "bishopfox": "bishopfox.com",
    "astra": "getastra.com", "align": "a-lign.com", "prescientassurance": "prescientassurance.com", "prescientsecurity": "prescientsecurity.com",
    "johansongroup": "johansongroup.net", "barradvisory": "barradvisory.com", "databricks": "databricks.com", "snowflake": "snowflake.com",
    "domo": "domo.com", "thoughtspot": "thoughtspot.com", "sigma": "sigmacomputing.com", "metabase": "metabase.com", "preset": "preset.io",
    "superset": "superset.apache.org", "lightdash": "lightdash.com", "explo": "explo.co", "cube": "cube.dev", "databox": "databox.com",
    "coupler": "coupler.io", "supermetrics": "supermetrics.com", "funnelio": "funnel.io", "improvado": "improvado.io", "panoply": "panoply.io",
    "peliqan": "peliqan.io", "definite": "definite.app", "portable": "portable.io", "fivetran": "fivetran.com", "airbyte": "airbyte.com",
    "stitch": "stitchdata.com", "matillion": "matillion.com", "dbt": "getdbt.com", "meltano": "meltano.com", "supabase": "supabase.com",
    "neon": "neon.tech", "clickhouse": "clickhouse.com", "motherduck": "motherduck.com", "duckdb": "duckdb.org", "crunchydata": "crunchydata.com",
    "mongodb": "mongodb.com", "postgresql": "postgresql.org", "mysql": "mysql.com", "notion": "notion.so", "airtable": "airtable.com", "miro": "miro.com",
    "loom": "loom.com", "calendly": "calendly.com", "webflow": "webflow.com", "wordpress": "wordpress.org", "slack": "slack.com", "zoom": "zoom.us",
    "discord": "discord.com", "facebook": "facebook.com", "instagram": "instagram.com", "metabusinesssuite": "facebook.com", "duolingo": "duolingo.com",
    "asana": "asana.com", "clickup": "clickup.com", "smartsheet": "smartsheet.com", "basecamp": "basecamp.com", "wrike": "wrike.com", "teamwork": "teamwork.com",
    "coda": "coda.io", "todoist": "todoist.com", "toggl": "toggl.com", "planview": "planview.com", "celoxis": "celoxis.com", "freedcamp": "freedcamp.com",
    "slite": "slite.com", "geekbot": "geekbot.com", "standuply": "standuply.com", "redmine": "redmine.org", "bugzilla": "bugzilla.org",
    "mantisbt": "mantisbt.org", "onesproject": "ones.com", "feedbear": "feedbear.com", "frill": "frill.co", "productlift": "productlift.dev",
    "uservoice": "uservoice.com", "livechat": "livechat.com", "happyfox": "happyfox.com", "liveagent": "liveagent.com", "desk365": "desk365.io",
    "supportbee": "supportbee.com", "helpdesk": "helpdesk.com", "spiceworks": "spiceworks.com", "freescout": "freescout.net", "zammad": "zammad.com",
    "osticket": "osticket.com", "gitbook": "gitbook.com", "servicenow": "servicenow.com", "launchdarkly": "launchdarkly.com", "optimizely": "optimizely.com",
    "configcat": "configcat.com", "cloudbees": "cloudbees.com", "consul": "hashicorp.com", "zapier": "zapier.com", "workato": "workato.com",
    "airbase": "airbase.com", "spendesk": "spendesk.com", "payhawk": "payhawk.com", "navan": "navan.com", "expensify": "expensify.com",
    "tipalti": "tipalti.com", "coupa": "coupa.com", "xero": "xero.com", "benepass": "getbenepass.com", "airwallex": "airwallex.com",
    "amexcorporateplatinum": "americanexpress.com", "chasebusiness": "chase.com", "morganstanley": "morganstanley.com", "yubikey": "yubico.com",
    "openphone": "openphone.com", "itglue": "itglue.com", "hootsuite": "hootsuite.com", "sproutsocial": "sproutsocial.com", "buffer": "buffer.com",
    "copyai": "copy.ai", "beehiiv": "beehiiv.com", "systemeio": "systeme.io", "unbounce": "unbounce.com", "vidyard": "vidyard.com", "g2": "g2.com",
    "runson": "runs-on.com", "warpbuild": "warpbuild.com", "thoroughgood": None, "fullservicepayrollprovider": None, "pusher": "pusher.com", "ably": "ably.com"}
def domain_of(canon, spelling):
    r = wd.get(canon) or {}
    site = r.get("website") if wd_valid(canon, r) else None
    if canon in DOMAIN_OVERRIDE: return DOMAIN_OVERRIDE[canon], "manual"
    if site:
        d = re.sub(r"^https?://(www\.)?", "", site).split("/")[0].lower(); return d, "wikidata"
    guess = re.sub(r"[^a-z0-9]", "", spelling.lower()) + ".com"
    return (guess, "guess") if guess in TRANCO else (None, "none")
def tranco_rank(dom):
    if not dom: return None
    parts = dom.split(".")
    for i in range(len(parts) - 1):            # try host, then registrable domain
        r = TRANCO.get(".".join(parts[i:]))
        if r: return r
    return None

# ---- G2 evidence: map G2 product / vendor spellings to our company-level canon -----------------------
G2_ALIAS = {"agentforcesales": "salesforce", "agentforceservice": "salesforce", "agentforcemarketing": "salesforce",
    "agentforcerevenue": "salesforce", "hubspotsaleshub": "hubspot", "hubspotmarketinghub": "hubspot", "servicehub": "hubspot",
    "hubspotcommercehub": "hubspot", "mondaycrm": "monday", "mondayworkplatform": "monday", "mondayservice": "monday", "mondaycom": "monday",
    "biginbyzohocrm": "zoho", "zohodesk": "zoho", "zohoprojects": "zoho", "zohoexpense": "zoho", "zohobilling": "zoho", "zohovault": "zoho",
    "zohobugtracker": "zoho", "gtmstudiopoweredbyzoominfo": "zoominfo", "zendeskforcustomerservice": "zendesk", "teamworkcom": "teamwork",
    "37signals": "basecamp", "nulab": "backlog", "intuitmailchimp": "mailchimp", "adobemarketoengage": "marketo", "adobe": "adobeacrobat",
    "adobeacrobatsign": "adobeacrobat", "runpoweredbyadp": "adp", "workforcenow": "adp", "deelpayroll": "deel", "deelhire": "deel",
    "trinetpeo": "trinet", "multiplierglobalpayroll": "multiplier", "multiplieremployerofrecord": "multiplier",
    "payoneerworkforcemanagement": "payoneer", "peblformerlyvelocityglobal": "pebl", "sapsuccessfactorshcm": "sapsuccessfactors",
    "amplitudesessionreplay": "amplitude", "hotjarbycontentsquare": "hotjar", "heapbycontentsquare": "heap", "clarity": "microsoftclarity",
    "billspendexpense": "bill", "ripplingfinance": "rippling", "ripplingit": "rippling", "navanformerlytripactions": "navan",
    "stripebilling": "stripe", "scrutautomation": "scrut", "keeperpasswordmanager": "keeper", "nordpassbusiness": "nordpass",
    "dashlanepasswordmanager": "dashlane", "protonpassforbusiness": "protonpass", "foxitpdfeditor": "foxit", "foxitesign": "foxit",
    "amazonredshift": "redshift", "googlecloudbigquery": "bigquery", "google": "bigquery", "azuredevopsserver": "azuredevops",
    "gitlabinc": "gitlab", "cartaequitysuite": "carta", "cakeequity": "cake", "harnessplatform": "harness",
    "optimizelywebexperimentation": "optimizely", "optimizelyfeatureexperimentation": "optimizely", "vwotesting": "vwo",
    "jiraservicemanagement": "jira", "atlassian": "jira", "frontapp": "front", "fin": "intercom", "funnel": "funnelio",
    "greenhousesoftware": "greenhouse", "wrikeinc": "wrike", "logrocketinc": "logrocket", "pendoio": "pendo", "otterai": "otter",
    "rampfinancial": "ramp", "snowflakeinc": "snowflake", "databricksinc": "databricks", "amazonwebservicesaws": "redshift",
    "jumpcloudinc": "jumpcloud", "getacceptinc": "getaccept", "remofirst": "remofirst", "microsoft": "microsoft"}
def g2key(s): k = c(s); return c(G2_ALIAS.get(k, k))

cat_by_sit = {}
for cat, v in g2.items():
    if cat.startswith("_"): continue
    for s in v["situations"]: cat_by_sit.setdefault(s, []).append(cat)

def g2_for(canon, situations):
    """Best G2 placement: prefer the categories of the brand's own situations, else any category."""
    own = {cat for s in situations for cat in cat_by_sit.get(s, [])}
    best = None
    for cat, v in g2.items():
        if cat.startswith("_"): continue
        for rank, (prod, vendor, rating, reviews) in enumerate(v["top"], 1):
            if canon in {g2key(prod), g2key(vendor)}:
                cand = (0 if cat in own else 1, rank, -reviews, cat)
                if best is None or cand < best: best = cand
    if best is None: return None
    return {"rank": best[1], "reviews": -best[2], "category": best[3], "in_own_category": best[0] == 0}

# ---- manual lists -------------------------------------------------------------------------------------
OOC = {"Microsoft", "Microsoft 365", "Microsoft Teams", "Excel", "MS Project", "Microsoft To Do", "Google Workspace", "Google Docs",
    "Google Sheets", "Gmail", "Google Chat", "Google Groups", "Google Collaborative Inbox", "Google Voice", "Outlook", "Slack", "Zoom",
    "Discord", "Facebook", "Instagram", "Meta Business Suite", "LinkedIn", "Indeed", "ZipRecruiter", "Duolingo", "App Store",
    "App Store Connect", "TestFlight", "Google Play", "Preview", "Loom", "Calendly",
    "Webflow", "WordPress", "Amex Corporate Platinum", "Chase Business", "AngelList", "Oracle", "SAP", "MongoDB", "PostgreSQL", "MySQL",
    "AWS RDS", "YubiKey", "G2", "Power Automate", "Loki", "Wellfound", "Otta", "Hired",
    "Built In", "Checkr", "Cobalt", "Bishop Fox", "Astra", "A-LIGN", "Prescient Assurance", "Prescient Security", "Johanson Group",
    "Barr Advisory", "Pave", "Radford", "Secfi", "EquityZen", "Default", "Full-service payroll provider"}
U = {"KeePass", "osTicket", "Bugzilla", "MantisBT", "Redmine", "Taiga", "FreeScout", "Gogs", "Forgejo", "Codeberg", "Sourcehut", "Gitea",
     "Superset", "Umami", "OpenReplay", "Flipt", "Lago", "Meltano", "DuckDB", "Novu", "Zammad", "Full-service payroll provider"}

# Manual overrides, each with its reason (the only judgment calls)
OVERRIDE = {
    "Carta": ("L1", "the cap-table category leader by any account; G2's equity page under-represents it (rank 8, 232 reviews)"),
    "Pulley": ("L2", "the other widely cited cap-table vendor; G2 rank 11"),
    "Stripe": ("L1", "named for Stripe Billing; the company is the payments leader"),
    "Microsoft Clarity": ("L2", "a Microsoft product with 55 G2 reviews; widely recommended free tool"),
    "Fivetran": ("L1", "data pipeline leader; ETL page rank 8 with 842 reviews"),
    "dbt": ("L1", "de facto standard transformation tool; no G2 category read for it"),
    "Airbyte": ("L2", "open-source pipeline company, Series B, well known in the sector"),
    "Stitch": ("L3", "Talend/Qlik pipeline product"), "Matillion": ("L2", "pipeline vendor, late stage"),
    "Tableau": ("L1", "BI leader (Salesforce)"), "Looker": ("L1", "BI leader (Google)"), "Power BI": ("L1", "BI leader (Microsoft)"),
    "Looker Studio": ("L1", "Google"), "Fabric": ("L1", "Microsoft"), "Synapse": ("L1", "Microsoft"),
    "Redshift": ("L1", "AWS; data-warehouse page rank 6"), "Athena": ("L2", "AWS query service"), "AWS Athena": ("L2", "AWS query service"),
    "Microsoft Dynamics 365": ("L1", "Microsoft; MQ leader in CRM"), "Marketo": ("L1", "Adobe; MQ leader in B2B marketing automation"),
    "Eloqua": ("L1", "Oracle Eloqua, long-standing enterprise marketing automation"), "Workday": ("L1", "HCM leader"), "ServiceNow": ("L1", "ITSM leader"),
    "Intercom": ("L1", "listed on G2's help-desk page as Fin (3,917 reviews)"), "Klaviyo": ("L1", "marketing-automation page rank 8, 1,362 reviews"),
    "Mailchimp": ("L1", "Intuit Mailchimp, 5,437 reviews"), "Expensify": ("L1", "expense page rank 8, 5,679 reviews"),
    "DocuSign": ("L1", "e-signature leader; rank 4"), "ZoomInfo": ("L1", "owner of Chorus; conversation-intelligence page rank 5"),
    "Chorus": ("L1", "ZoomInfo product"), "Hotjar": ("L2", "Contentsquare-owned; session-replay page rank 8"), "Heap": ("L2", "Contentsquare-owned"),
    "Zuora": ("L1", "subscription billing incumbent; no G2 placement read"), "Recurly": ("L2", "subscription-billing page rank 5"),
    "Optimizely": ("L1", "experimentation leader"), "Metabase": ("L2", "open-source BI company with a hosted product"),
    "Mode": ("L2", "ThoughtSpot-owned BI"), "Hex": ("L2", "data workspace, Series B+"), "Sigma": ("L2", "cloud BI, late stage"),
    "ThoughtSpot": ("L1", "BI leader"), "Domo": ("L1", "ETL page rank 5 with 1,092 reviews"),
    "Chatwoot": ("L4", "open-source help desk company"), "Crisp": ("L3", "chat and support vendor"),
    "MotherDuck": ("L4", "DuckDB cloud, early stage"), "PostHog": ("L1", "feature-management page rank 3"),
    "Justworks": ("L2", "PEO; EOR page rank 14 with 1,127 reviews"), "Papaya Global": ("L2", "EOR / global payroll, late stage"), "Monday": ("L1", "monday.com; G2 CRM rank 4 and PM rank 4"),
    "Velocity Global": ("L2", "now Pebl; EOR page rank 15"), "Pebl": ("L2", "formerly Velocity Global"),
    "Lever": ("L2", "ATS challenger (Employ)"), "iCIMS": ("L2", "enterprise ATS"), "SmartRecruiters": ("L2", "enterprise ATS"),
    "Taleo": ("L1", "Oracle"), "SAP SuccessFactors": ("L1", "SAP; ATS page rank 12"), "Workable": ("L2", "ATS page rank 14, 706 reviews"),
    "Lemon Squeezy": ("L3", "Stripe-acquired MoR"), "Paddle": ("L2", "subscription-billing page rank 8"),
    "Vanta": ("L1", "security-compliance rank 1"), "Wave Payroll": ("L3", "H&R Block-owned small-business payroll"),
    "Square Payroll": ("L2", "Block; POS product on the billing page"), "Paychex": ("L1", "payroll incumbent; no G2 placement read"),
    "Google Optimize": ("U", "discontinued product"),
    "Anrok": ("L3", "Series C, $109M raised (Crunchbase), 100-250 staff"), "Rho": ("L3", "business banking fintech, $100M+ raised"),
    "Airbase": ("L3", "$250M raised, acquired by Paylocity"), "Fidelity Private Shares": ("L3", "Fidelity product; G2 equity page rank 4"),
    "JazzHR": ("L3", "long-standing SMB ATS, now part of Employ"), "Yousign": ("L3", "French e-signature leader, 100+ staff"),
    "Census": ("L3", "reverse-ETL vendor, Series B $80M+"), "Metronome": ("L3", "usage billing, Series C $128M"),
    "Bombora": ("L3", "established intent-data vendor, 200+ staff"), "Copy.ai": ("L3", "widely known AI writing tool"),
    "Lyssna": ("L3", "formerly UsabilityHub, established research tool"), "Read AI": ("L3", "$50M raised, widely used notetaker"),
    "Pipeline CRM": ("L3", "long-standing SMB CRM (PipelineDeals)"), "11x": ("L4", "San Francisco AI SDR startup; Wikidata country was wrong"),
    "Google Analytics": ("L1", "web analytics leader (Google)"),
    "Firebase": ("L1", "Google; Remote Config and FCM are real candidates in feature flags and push"),
    "Azure": ("L1", "Microsoft cloud; App Configuration and DevOps are real candidates"), "Google Cloud Platform": ("L1", "Google cloud"),
    "Trello": ("L1", "Atlassian; the household-name Kanban tool"), "Confluence": ("L2", "Atlassian wiki, named as a PM adjunct"), "GCP Feature Flags": ("U", "not a product name"),
    "Thoroughgood": ("U", "not identifiable as a vendor"), "JuggleHire": ("L4", "small ATS"),
}


WD_OK = re.compile(r"compan|software|platform|service|startup|business|provider|firm|application|tool|SaaS|website|brand|corporation|enterprise|product|payment|fintech|bank|open[- ]source|framework|library|\bapp\b|database|search engine|marketplace|network", re.I)
def wd_valid(canon, r):
    """Accept a Wikidata match only if its description reads as a company/product, or the description is
    empty and the label equals one of our spellings. Name collisions (Copper the element, Apollo the name) are dropped."""
    if not r.get("qid"): return False
    d = r.get("description") or ""
    if WD_OK.search(d): return True
    spell = {x.lower() for x in (brands.get(canon) or {}).get("spellings", [])}
    return (not d.strip()) and (r.get("label") or "").lower() in spell

def wd_get(canon):
    r = wd.get(canon) or {}
    if not wd_valid(canon, r): r = {}
    emp = r.get("employees")
    try: emp = int(float(emp)) if emp not in (None, "") else None
    except ValueError: emp = None
    return r.get("sitelinks") or 0, emp, r.get("country"), bool(r.get("qid"))


def tier_for(canon, v):
    g = g2_for(canon, v["situations"]); sl, emp, country, found = wd_get(canon)
    dom, dsrc = domain_of(canon, v["spellings"][0]); tr = tranco_rank(dom)
    ev = {"g2": g, "sitelinks": sl, "employees": emp, "country": country, "wikidata": found, "domain": dom, "domain_source": dsrc, "tranco": tr}
    if g and ((g["rank"] <= 3 and g["reviews"] >= 500) or (g["rank"] <= 5 and g["reviews"] >= 1000)): return "L1", "g2", ev
    if (g and g["reviews"] >= 300) or (tr is not None and tr <= 20000) or sl >= 10 or (emp is not None and emp >= 1000): return "L2", "g2" if g else ("tranco" if tr else "wikidata"), ev
    if (g and g["reviews"] >= 50) or (tr is not None and tr <= 200000) or sl >= 3 or (emp is not None and emp >= 100): return "L3", "g2" if g else ("tranco" if tr else "wikidata"), ev
    if country and country not in ("United States of America", "United States"): return "L5", "wikidata", ev
    return "L4", "tranco" if tr else ("wikidata" if found else "none"), ev


ooc_c = {c(n) for n in OOC}; u_c = {c(n) for n in U}; ov_c = {c(n): (t, why) for n, (t, why) in OVERRIDE.items()}
out = {}
for canon, v in brands.items():
    tier, src, ev = tier_for(canon, v)
    if canon in ooc_c: tier, src = "OOC", "manual"
    if canon in u_c: tier, src = "U", "manual"
    if canon in ov_c: tier, src = ov_c[canon][0], "override: " + ov_c[canon][1]
    ev["hn_stories_3y"] = (HN.get(canon) or {}).get("stories_3y"); ev["ph_best_votes"] = (PH.get(canon) or {}).get("best_votes")
    ev["wikidata_label"] = (wd.get(canon) or {}).get("label"); ev["wikidata_description"] = (wd.get(canon) or {}).get("description")
    band = {"L1": "leaders", "L2": "established", "L3": "established", "L4": "longtail", "L5": "longtail"}.get(tier, tier)
    # display name: the spelling that IS the company-level canon (e.g. "Salesforce" among Pardot/Salesforce CPQ), else the shortest
    own = [x for x in v["spellings"] if canon_name(x) == canon]
    name = own[0] if own else min(v["spellings"], key=len)
    out[canon] = {"tier": tier, "band": band, "name": name, "source": src, "evidence": ev, "spellings": v["spellings"], "situations": v["situations"]}

(ROOT / "data" / "tiers" / "tiers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
cnt = Counter(o["tier"] for o in out.values()); order = ["L1", "L2", "L3", "L4", "L5", "OOC", "U"]
md = ["# Prominence tiers (rule-based) for review\n", f"{len(out)} brands. " + ", ".join(f"{k} {cnt[k]}" for k in order) + "\n",
      "Rule in analysis/make_tiers.py. Each line: brand (situations; source; G2 rank/reviews and category; Wikipedia editions; employees; country).\n"]
for tier in order:
    md.append(f"\n## {tier} ({cnt[tier]})\n")
    for canon, o in sorted(out.items(), key=lambda kv: kv[1]["spellings"][0].lower()):
        if o["tier"] != tier: continue
        e = o["evidence"]; g = e["g2"]
        gs = f"G2 #{g['rank']}/{g['reviews']} {g['category']}" if g else "not on G2 page"
        md.append(f"- {o['name']}  (sit {','.join(map(str, o['situations']))}; {o['source']}; {gs}; tranco {e['tranco']} ({e['domain']}, {e['domain_source']}); wiki {e['sitelinks']}; emp {e['employees']}; {e['country']}; HN {e['hn_stories_3y']}; PH {e['ph_best_votes']})")
(ROOT / "data" / "tiers" / "tiers_review.md").write_text("\n".join(md))
print(f"{len(out)} brands:", {k: cnt[k] for k in order})
unused = [n for n in list(OOC) + list(U) + list(OVERRIDE) if c(n) not in brands]
if unused: print("names in manual lists not in the union (typo?):", ", ".join(sorted(unused)))
