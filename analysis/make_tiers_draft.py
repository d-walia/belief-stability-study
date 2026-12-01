#!/usr/bin/env python3
"""Prominence tiers for every brand in the union (STUDY.md 4.8, following Jack et al. 2605.27439 §3.1).

    python3 analysis/make_tiers.py        # -> data/tiers/tiers.json + data/tiers/tiers_review.md

Tiers: L1 category leaders, L2 challengers, L3 mid-market, L4 specialists / early-stage, L5 regional
players. Two extra tags for names in the union that fall outside their catalog design:
  OOC  platforms, generic productivity tools and channels named as a workaround or in another role
       (Excel, Google Sheets, Notion, Slack, the App Store, LinkedIn, a bank): real prominence, not a
       vendor in the sector. Reported separately, never inside L1-L5.
  U    open-source projects, generic phrases, or names not identifiable as a vendor.
Sources: "g2" = in the G2 category top listings read on 2026-09-29 (data/tiers/g2_top_listings.json);
"gartner" = a Gartner Magic Quadrant leader or analyst-recognised leader in that sector as publicly
reported; "llm-draft" = Claude's draft from the tier definitions, checked by Dhruv (their fallback path:
LLM-curated draft followed by manual review). Tagging used the brand NAME LIST ONLY; no pick or mention
counts were consulted. Tier is per company, the same level as the alias table. A name in several lists
takes the LAST list it appears in, in the order the lists are applied below (broad first, specific last).
"""
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "extract"))
from common import canon_name, apply_alias  # noqa: E402

G2, GA, LLM = "g2", "gartner", "llm-draft"

L1_G2 = ["Salesforce", "HubSpot", "Pipedrive", "Zoho", "Bigin by Zoho", "Monday", "ActiveCampaign", "Gong", "Fathom",
    "ZoomInfo", "Chorus", "LaunchDarkly", "Zendesk", "Freshdesk", "Freshworks", "Freshservice", "Freshsales", "Freshteam",
    "Jira", "Asana", "Smartsheet", "ClickUp", "GitHub", "GitHub Actions", "GitLab", "GitLab CI", "Bitbucket", "Braze",
    "OneSignal", "ADP", "RUN Powered by ADP", "Roll by ADP", "Gusto", "Paycom", "Paychex", "Rippling", "Deel", "Remote",
    "TriNet", "Greenhouse", "BambooHR", "Paylocity", "Amplitude", "Pendo", "Mixpanel", "PostHog", "LogRocket", "FullStory",
    "Contentsquare", "SAP Concur", "Concur", "Ramp", "Navan", "BILL", "BILL Divvy", "Brex", "Xero", "Chargebee",
    "NetSuite", "NetSuite CRM", "Vanta", "Drata", "Secureframe", "1Password", "Bitwarden",
    "LastPass", "Keeper", "Adobe Acrobat", "Acrobat", "Adobe Sign", "Adobe Reader", "Adobe Fill and Sign", "PandaDoc",
    "DocuSign", "Databricks", "BigQuery", "Snowflake", "AWS Redshift", "Multiplier", "G-P", "Stripe",
    ]
L1_GARTNER = ["Microsoft", "Oracle", "SAP", "SAP Ariba", "Workday", "Adobe Marketo", "Marketo", "Pardot", "Eloqua",
    "Oracle Eloqua", "Dynamics 365 Sales", "Dynamics 365 Customer Insights – Journeys", "Tableau", "Power BI",
    "Looker", "Google Looker Studio", "Looker Studio", "Google Data Studio", "Microsoft Fabric", "Synapse", "Azure",
    "Azure DevOps", "Google Cloud Platform", "Google Analytics", "GA4", "Firebase", "AWS Athena", "Athena", "AWS SES",
    "Amazon SES", "AWS AppConfig", "AWS CodeCommit", "ServiceNow", "Coupa", "Zuora", "Intercom", "Klaviyo", "Mailchimp", "Optimizely", "Dropbox Sign", "HelloSign/Dropbox Sign",
    "Fivetran", "dbt", "dbt Cloud", "Carta", "Expensify", "Hotjar",
    "QuickBooks", "Square Payroll", "SAP SuccessFactors", "Taleo", "Shareworks", ]
L2 = ["Justworks", "Mercury", "Linear", "UserTesting", "Typeform", "Recurly", "Quantum Metric", "Dashlane", "NordPass", "Customer.io", "Iterable", "6sense", "Demandbase", "Gainsight", "Clari", "Clari Copilot", "Outreach", "Salesloft", "Sigma", "ThoughtSpot", "Lever", "Workable", "iCIMS", "SmartRecruiters", "Sage Intacct", "Glassbox", "Domo", "Jotform Sign", "JumpCloud", "Sprinto", "Grafana", "Sentry", "Datadog", "New Relic", "Snyk", "Jamf", "Okta", "MongoDB", "Segment", "Twilio", "SendGrid", "Workato", "Zapier", "Braintree", "Adyen", "Avalara", "Close", "Attio", "Fireflies", "Otter", "Dialpad", "Aircall", "Help Scout", "Front", "Brevo", "Oyster", "Velocity Global", "Papaya Global", "Papaya", "Ashby", "Clarity", "Fathom", "Pulley", "Glassbox", "Domo", "Jotform Sign", "JumpCloud", "Sprinto", "Copper", "Insightly", "Creatio", "SugarCRM", "Avoma", "tl;dv", "Basecamp", "Wrike", "Teamwork", "Shortcut", "Productboard", "Aha!", "YouTrack", "MailerLite", "Kit", "ConvertKit", "Omnisend", "RemoFirst", "JazzHR", "Breezy", "Teamtailor", "Mouseflow", "Smartlook", "Crazy Egg", "Lucky Orange", "VWO", "Maze", "Spendesk", "Pleo", "Payhawk", "Maxio", "Chargify", "ChartMogul", "Ledgy", "Cake", "Qapita", "Statsig", "Split", "Harness", "Unleash", "Flagsmith", "GrowthBook", "Heap", "Userpilot", "Apollo", "Drift", "ClickHouse", "Supabase", "Metabase", "Mode", "Hex", "Airbyte", "Postmark", "CleverTap", "Coda", "Hiver", "Gorgias", "Airbase", "Tipalti", "Paddle", "Lemon Squeezy", "Kandji", "Scrut", "SignNow", "Fidelity Private Shares", "Warp", "Orb", "Metronome", "Lago", "Missive", "Mantle", "Knock", "Courier", "Resend", "Plausible", "MotherDuck", "Neon", "Todoist", "Canny", "Fellow", "Read AI", "Bitrix24", "Hootsuite", "Sprout Social", "Buffer", "Cognism", "Clay", "Clearbit", "Chili Piper", "Vidyard", "Unbounce", "Beehiiv", "Census", "Hightouch", "RudderStack", "Snowplow", "CircleCI", "Matillion", "Stitch", "Supermetrics", "Anrok", "Thoropass", "Proton Pass", "OneSpan Sign", "Yousign", "OnPay", "Patriot", "Homebase", "Wave Payroll", "Safeguard Global", "Payoneer WFM", "Recruitee", "Sprig", "Rho", "FastSpring", "Keap", "HappyFox", "LiveAgent", "Backlog", "Bugsnag", "Rollbar", "MoEngage", "Airship", "Chatwoot", "Crisp", "Toggl", "Planview", "UserVoice", "DealHub", "Proposify", "Cobalt", "Bishop Fox", "Astra", "Foxit", "Wellfound", "Hired", "Built In", "Copy.ai"]
L3 = ["Atlas HXM", "LTSE Equity", "Papaya", "EngageBay", "Insider One", "Drip", "Skuad", "Boundless", "Manatal", "Pinpoint", "Gem", "GoodTime", "HackerRank", "TestGorilla", "Baremetrics", "ProfitWell", "Strike Graph", "RoboForm", "Signeasy", "SignWell", "GetAccept", "Funnel.io", "Improvado", "Preset", "Superset", "Vestd", "SeedLegals", "Leadfeeder", "LeanData", "Qualified", "Lemlist", "Instantly", "Kixie", "OpenPhone", "IT Glue", "Securden", "Pushwoosh", "PushEngage", "SendPulse", "Wisepops", "UXCam", "OpenReplay", "Lyssna", "Qualaroo", "Survicate", "Pusher", "Ably", "Cube", "Databox", "Panoply", "Coupler.io", "Crunchy Data", "Lightdash", "Celoxis", "Freedcamp", "Slite", "Grain", "Sybill", "Scratchpad", "BoostUp", "Pipeline CRM", "SuperOffice", "Salesflare", "Streak", "Systeme.io", "Zenskar", "Ordway", "BillingPlatform", "m3ter", "Scytale", "A-LIGN", "Prescient Assurance", "Prescient Security", "Kolide", "JupiterOne", "SafeBase", "Checkr", "Signaturely", "SignRequest", "Eversign", "Xodo Sign", "BoldSign", "DocHub", "SmallPDF", "Mesh", "Zeni", "Aspire", "Airwallex", "Pave", "Radford", "Secfi", "EquityZen", "Atlas", "Spiceworks", "GitBook", "Otta", "Factorial", "JOIN", "Spark Hire", "Codeberg", "Gitea", "Dependabot", "Simple Analytics", "Umami", "HappyFox", "LiveAgent", "Backlog", "Bugsnag", "Rollbar", "MoEngage", "Airship", "Keap", "OnPay", "Patriot", "Homebase", "Wave Payroll", "Safeguard Global", "Payoneer WFM", "Recruitee", "Sprig", "Rho", "FastSpring", "Anrok", "TaxJar", "Thoropass", "Proton Pass", "OneSpan Sign", "Yousign", "Matillion", "Stitch", "Supermetrics", "CircleCI", "Census", "Hightouch", "RudderStack", "Snowplow", "Cognism", "Clay", "Clearbit", "Chili Piper", "Vidyard", "Unbounce", "Bombora", "Beehiiv", "Hootsuite", "Sprout Social", "Buffer", "Knock", "Courier", "Resend", "Plausible", "Chatwoot", "Crisp", "MotherDuck", "Neon", "Todoist", "Toggl", "Planview", "Canny", "UserVoice", "Fellow", "Read AI", "DealHub", "Proposify", "Bitrix24", "Warp", "Orb", "Metronome", "Lago", "Cobalt", "Bishop Fox", "Astra", "Foxit", "Mantle", "Missive", "Wellfound", "Hired", "Built In", "Copy.ai", "Kandji", "Scrut", "SignNow", "Airbase", "Tipalti", "Paddle", "Lemon Squeezy", "Statsig", "Split", "Harness", "Unleash", "Flagsmith", "GrowthBook", "Fidelity Private Shares", "Heap", "Userpilot", "Apollo", "Drift", "ClickHouse", "Supabase", "Metabase", "Mode", "Hex", "Airbyte", "Postmark", "CleverTap", "Coda", "Hiver", "Gorgias", "Copper", "Insightly", "Creatio", "SugarCRM", "Avoma", "tl;dv", "Basecamp", "Wrike", "Teamwork", "Shortcut", "Productboard", "Aha!", "YouTrack", "MailerLite", "ConvertKit", "Kit", "Omnisend", "RemoFirst", "JazzHR", "Breezy", "Teamtailor", "Mouseflow", "Smartlook", "Crazy Egg", "Lucky Orange", "VWO", "Maze", "Spendesk", "Pleo", "Payhawk", "Maxio", "Chargify", "ChartMogul", "Ledgy", "Cake", "Qapita", "Pulley", "JuggleHire", "Thoroughgood"]
L4 = ["JuggleHire", "Thoroughgood", "Highlight", "SessionStack", "Zuko", "Userberry", "Explo", "DuckDB", "Meltano", "Evidence", "Count", "Height",
    "Plane", "Taiga", "Redmine", "Granola", "Claap", "Laxis", "Plaud", "Plaud Note Pro", "Supernormal", "Tactiq",
    "Folk", "Loops", "Breakcold", "Make", "Amberflo", "Togai", "Solvimon", "Octane", "Flexprice", "Billsby", "Creem",
    "Dodo Payments", "Fungies", "UniBee", "Oneleet", "Comp AI", "ComplyJet", "Tugboat Logic", "Johanson Group",
    "Barr Advisory", "Fleetsmith", "CloudQuery", "Steampipe", "Document eSign", "EzSignly", "eSignatures.io",
    "Definite", "Peliqan", "Portable", "June.so", "Benepass", "Slash", "Capdesk", "Capbase", "Capboard", "Eqvista",
    "Gust Equity Management", "Option Impact", "Forgejo", "Gogs", "Sourcehut", "RunsOn", "WarpBuild", "Payroll4Free",
    "Arc", "Borderless AI", "Pebl", "Playroll", "RemotePeople", "RemotelyTalents", "Transformify", "Desk365",
    "SupportBee", "HelpDesk", "FreeScout", "Geekbot", "Standuply", "ONES Project", "FeedBear", "Frill", "ProductLift",
    "Vibe", "Vibe Dot", "Weflow", "Coffee", "Doolittle", "Dover", "GoHire", "11x", "Artisan", "Default", "ConfigCat",
    "DevCycle", "Eppo", "Flipt", "Schematic", "Maestra", "SuprSend", "EmailOctopus", "TeamPassword", "Novu", "Zammad",
    "Google Optimize", "GCP Feature Flags"]
L5 = ["Bridge In", "CXC", "EuroDev", "Lano", "Leap29", "Mercans", "PortuGer", "WorkMotion"]
OOC = ["Loki", "Microsoft", "Microsoft 365", "Microsoft Teams", "Excel", "Microsoft Excel", "MS Project", "Microsoft To Do",
    "Google Workspace", "Google Docs", "Google Sheets", "Gmail", "Google Chat", "Google Group",
    "Google Collaborative Inbox", "Google Voice", "Outlook", "Slack", "Zoom", "Discord", "Facebook", "Instagram",
    "Meta Business Suite", "LinkedIn", "LinkedIn Jobs", "LinkedIn Recruiter", "LinkedIn Recruiter Lite",
    "LinkedIn Lead Gen Forms", "Indeed", "ZipRecruiter", "Duolingo", "Apple App Store", "App Store",
    "App Store Connect", "Apple App Store Connect", "TestFlight", "Google Play", "Apple Preview", "Preview",
    "Notion", "Airtable", "Trello", "Miro", "Confluence", "Loom", "Calendly", "Webflow", "WordPress",
    "Amex Corporate Platinum", "Chase Business", "Morgan Stanley", "AngelList", "Oracle", "SAP", "Twilio",
    "MongoDB", "PostgreSQL", "MySQL", "AWS RDS", "Azure", "Google Cloud Platform", "Firebase", "Consul",
    "AWS Parameter Store", "CloudBees", "YubiKey", "G2", "Power Automate", "Sage Intacct"]
U = ["full-service payroll provider", "KeePass", "osTicket", "Bugzilla", "MantisBT"]

ASSIGN = {}
def tag(tier, src, names, note):
    for n in names:
        ASSIGN[apply_alias(canon_name(n))] = {"tier": tier, "source": src, "note": note}

for names, tier, src, note in [
    (L3, "L3", LLM, "mid-market brand, established but not a category leader; draft"),
    (L2, "L2", LLM, "challenger in its sector; draft from the tier definitions"),
    (L4, "L4", LLM, "specialist or early-stage company (seed to Series A / YC-era); draft"),
    (L5, "L5", LLM, "regional player outside the US core market; draft"),
    (L1_GARTNER, "L1", GA, "category leader by public Gartner Magic Quadrant or analyst standing"),
    (L1_G2, "L1", G2, "top of the G2 category listing on 2026-09-29 with a large review base"),
    (OOC, "OOC", LLM, "platform, generic tool or channel named as a workaround or in another role"),
    (U, "U", LLM, "open-source project, generic phrase, or not identifiable as a vendor"),
]:
    tag(tier, src, names, note)

brands = json.loads((ROOT / "data" / "tiers" / "brands_to_tag.json").read_text())
out = {}
for canon, v in brands.items():
    a = ASSIGN.get(canon, {"tier": "REVIEW", "source": "", "note": "not in any list"})
    out[canon] = dict(a, spellings=v["spellings"], situations=v["situations"])
(ROOT / "data" / "tiers" / "tiers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
c = Counter(o["tier"] for o in out.values())
order = ["L1", "L2", "L3", "L4", "L5", "OOC", "U", "REVIEW"]
md = ["# Prominence tier draft for review\n", f"{len(out)} brands. " + ", ".join(f"{k} {c[k]}" for k in order) + "\n",
      "Company level. Please check L1/L2 first, then anything under REVIEW. Change a tier by moving the name between\n"
      "the lists in analysis/make_tiers.py and re-running it; every change is then in git.\n"]
for tier in order:
    md.append(f"\n## {tier} ({c[tier]})\n")
    for canon, o in sorted(out.items(), key=lambda kv: kv[1]["spellings"][0].lower()):
        if o["tier"] == tier:
            md.append(f"- {o['spellings'][0]}  (sit {','.join(map(str, o['situations']))}; {o['source']})")
(ROOT / "data" / "tiers" / "tiers_review.md").write_text("\n".join(md))
print(f"{len(out)} brands:", {k: c[k] for k in order})
rv = [o["spellings"][0] for o in out.values() if o["tier"] == "REVIEW"]
if rv: print("REVIEW:", ", ".join(rv))
