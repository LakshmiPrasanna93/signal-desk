"""Generate a synthetic multi-source customer feedback dataset.

Outputs (written next to this script):
  product_lines.csv   5 fictional product lines + leads
  companies.csv       40 fictional customer companies
  raw_requests.csv    300 raw requests from 3 sources (what the pipeline sees)
  answer_key.csv      hidden ground truth (theme + product line) for evals only
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

import sys
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 42  # 42 = main set; other seeds = tuning (dev) sets
N_REQUESTS = 300
OUT = Path(__file__).parent / ("" if SEED == 42 else f"dev_seed{SEED}")
OUT.mkdir(exist_ok=True)
rng = random.Random(SEED)


def lc(s):
    """Lower-case the first letter only, keeping acronyms like SSO/SCIM/API intact."""
    return s[0].lower() + s[1:] if s[:2] != s[:2].upper() else s


# ---------------------------------------------------------------- product lines
PRODUCT_LINES = [
    ("ADM", "Admin & Access", "Priya Raman",
     "Users, roles, permissions, SSO, provisioning, admin audit trail"),
    ("RPT", "Reporting & Analytics", "Marcus Chen",
     "Dashboards, reports, exports, trends, benchmarks, data warehouse feeds"),
    ("INT", "Integrations & API", "Elena Ruiz",
     "Public API, webhooks, CRM/ITSM/HRIS connectors, API keys"),
    ("WFL", "Workflow & Automation", "David Okafor",
     "Approvals, assignment rules, SLAs, task templates, bulk actions, alerts"),
    ("MOB", "Mobile & Field Experience", "Aisha Khan",
     "Mobile app: offline, capture, push notifications, language, accessibility"),
]

# ---------------------------------------------------------------- themes
# theme_id: (product line, [request phrasings], [customer quotes])
# A few themes are deliberately cross-cutting (marked) to make classification realistic.
THEMES = {
    "ADM-01": ("ADM", [
        "Custom roles with granular permissions",
        "Ability to create our own roles instead of fixed admin/user",
        "Field-level permission control for different user types",
    ], [
        "Right now everyone is either a full admin or a viewer, there's nothing in between.",
        "We have to give supervisors admin rights just so they can see one report, which our security team hates.",
        "I need a role that can edit users in their site but not touch billing.",
    ]),
    "ADM-02": ("ADM", [
        "SSO login with Okta / Azure AD",
        "SAML single sign-on support",
        "Enforce SSO and disable password login",
    ], [
        "IT won't approve the rollout until we can log in through Okta.",
        "Our users keep forgetting a separate password, they just want to use their Microsoft login.",
        "Security audit flagged that we still allow local passwords.",
    ]),
    "ADM-03": ("ADM", [
        "Bulk user import and deactivation via CSV",
        "Upload users in bulk instead of one by one",
        "Mass update user details from a spreadsheet",
    ], [
        "We onboarded 400 seasonal staff and had to add every one of them by hand.",
        "It took my admin two full days to deactivate people after the reorg.",
        "Give me a template I can fill in and upload, that's all I need.",
    ]),
    "ADM-04": ("ADM", [
        "Audit log of admin changes",
        "History of who changed settings and when",
        "Track permission changes for compliance",
    ], [
        "Someone changed a setting last week and nobody can tell me who did it.",
        "Our auditors asked for a record of every permission change and we couldn't produce it.",
        "When something breaks I need to see what changed before it broke.",
    ]),
    "ADM-05": ("ADM", [
        "Regional / group-level admin delegation",
        "Let site managers administer only their own location",
        "Scoped admin rights per business unit",
    ], [
        "Head office is the bottleneck for every small change at our 30 depots.",
        "I want each region to manage its own people without seeing the others.",
        "Our franchise owners should be able to add their own staff.",
    ]),
    "ADM-06": ("ADM", [  # cross-cutting with INT
        "Automatic user deprovisioning via SCIM",
        "Remove access automatically when an employee leaves",
        "SCIM provisioning from our identity provider",
    ], [
        "Leavers still had access for weeks because nobody told the admin.",
        "Our IdP already knows who left, the product should just pick that up.",
        "Manual offboarding is a compliance risk for us.",
    ]),
    "RPT-01": ("RPT", [
        "Scheduled email reports",
        "Send reports automatically every Monday morning",
        "Subscribe stakeholders to a weekly report",
    ], [
        "Every Monday I log in, export the same report and email it to five people.",
        "Our execs will never log in, they want it in their inbox.",
        "I just want to set it once and forget about it.",
    ]),
    "RPT-02": ("RPT", [
        "Custom dashboard builder",
        "Configurable dashboard widgets per user",
        "Let us build our own dashboards",
    ], [
        "The default dashboard shows things we don't care about and hides what we do.",
        "Every manager wants a different view and we can't give them that.",
        "We end up rebuilding the dashboard in Excel every week.",
    ]),
    "RPT-03": ("RPT", [
        "Export reports to Excel with filters kept",
        "CSV export that respects the filters applied",
        "Better export options for reports",
    ], [
        "When I export, all my filters are gone and I get 20,000 rows.",
        "The export columns don't match what's on screen.",
        "Finance needs this in Excel and the current export is unusable.",
    ]),
    "RPT-04": ("RPT", [
        "Benchmarking against industry peers",
        "Compare our performance with similar companies",
        "Peer benchmark report",
    ], [
        "My CFO keeps asking whether our numbers are good or bad compared to others.",
        "Without a benchmark I can't tell if we're improving or the whole industry is.",
        "We'd use anonymised peer data to set targets.",
    ]),
    "RPT-05": ("RPT", [
        "Trend and year-over-year comparison",
        "Show trends over time, not just this month",
        "Period-over-period comparison in reports",
    ], [
        "I can only see this month, I have to stitch history together myself.",
        "Leadership wants to see if we're better than last year.",
        "A simple trend line would save me hours every quarter.",
    ]),
    "RPT-06": ("RPT", [  # cross-cutting with INT
        "Data warehouse export to Snowflake / BigQuery",
        "Daily data feed into our warehouse",
        "Raw data export for our BI team",
    ], [
        "Our BI team wants all the data in Snowflake next to everything else.",
        "We pay for Power BI and can't get your data into it cleanly.",
        "Scraping exports every night is fragile and breaks all the time.",
    ]),
    "INT-01": ("INT", [
        "Public REST API with higher rate limits",
        "Increase API rate limits",
        "More complete public API coverage",
    ], [
        "We hit the rate limit within ten minutes of our nightly sync.",
        "Half the objects we need aren't in the API at all.",
        "Our developers gave up and went back to CSV.",
    ]),
    "INT-02": ("INT", [
        "Webhooks for real-time events",
        "Push events to our systems instead of polling",
        "Event subscriptions via webhook",
    ], [
        "We're polling every minute just to know if something changed.",
        "We need to react within seconds, not wait for a batch job.",
        "Webhooks would let us kill a whole polling service.",
    ]),
    "INT-03": ("INT", [
        "Native Salesforce integration",
        "Sync records with Salesforce",
        "Salesforce connector",
    ], [
        "Our account teams live in Salesforce and never see this data.",
        "We built a custom Salesforce sync and it breaks every release.",
        "Sales should see this without logging into another tool.",
    ]),
    "INT-04": ("INT", [
        "ServiceNow ticketing integration",
        "Create tickets in our ITSM tool automatically",
        "Two-way sync with ServiceNow / Jira Service Management",
    ], [
        "Our ops team copies issues into ServiceNow by hand.",
        "Tickets get out of sync between the two systems.",
        "We need an incident here to open a ticket there automatically.",
    ]),
    "INT-05": ("INT", [  # cross-cutting with ADM
        "HRIS sync with Workday for user records",
        "Pull employee data from Workday",
        "Keep user details in sync with our HR system",
    ], [
        "Job titles and managers here are always out of date versus Workday.",
        "HR is the source of truth, we shouldn't maintain users twice.",
        "Every org change means a week of manual updates.",
    ]),
    "INT-06": ("INT", [
        "API key management per environment",
        "Separate API keys for sandbox and production",
        "Rotate and scope API keys",
    ], [
        "We have one API key shared by every integration, which is a security problem.",
        "We can't rotate the key without breaking everything at once.",
        "Our developers need a sandbox key they can't break production with.",
    ]),
    "WFL-01": ("WFL", [
        "Configurable approval workflows",
        "Multi-step approvals before changes go live",
        "Approval chain based on amount or type",
    ], [
        "Approvals happen over email today and things fall through the cracks.",
        "Anything over a threshold needs two sign-offs and the tool can't do that.",
        "We need a manager and then finance to approve, in that order.",
    ]),
    "WFL-02": ("WFL", [
        "Auto-assign tasks based on rules",
        "Route new items to the right team automatically",
        "Assignment rules by region or category",
    ], [
        "A coordinator spends her whole morning assigning items.",
        "Things sit unassigned overnight because nobody triaged them.",
        "If it's from the north region it should just go to the north team.",
    ]),
    "WFL-03": ("WFL", [
        "SLA escalation alerts",
        "Escalate items that breach SLA",
        "Warn before deadlines are missed",
    ], [
        "We only find out we missed an SLA when the customer complains.",
        "I want an alert to the manager when something is about to breach.",
        "Overdue items are invisible until month-end reporting.",
    ]),
    "WFL-04": ("WFL", [
        "Recurring task templates",
        "Schedule repeating tasks automatically",
        "Templates for routine checklists",
    ], [
        "We create the same weekly inspection task by hand every Friday.",
        "Our team forgets the monthly checks because nothing reminds them.",
        "A template with a schedule would replace a spreadsheet we maintain.",
    ]),
    "WFL-05": ("WFL", [
        "Bulk actions on queue items",
        "Select many items and update them at once",
        "Mass close or reassign items",
    ], [
        "Closing 200 items one at a time is absurd.",
        "After a reorg we had to reassign everything individually.",
        "Please just give us select-all and an action menu.",
    ]),
    "WFL-06": ("WFL", [  # cross-cutting with INT
        "Notifications to Slack / Microsoft Teams",
        "Post alerts into a Teams channel",
        "Slack alerts for important events",
    ], [
        "Nobody reads the email notifications, everyone is in Teams all day.",
        "We want critical alerts in a Slack channel the whole team watches.",
        "Email alerts get buried, chat is where we actually respond.",
    ]),
    "MOB-01": ("MOB", [
        "Offline mode in the mobile app",
        "Work without signal and sync later",
        "Mobile app should not lose data when offline",
    ], [
        "Our field staff work in basements and rural areas with no signal.",
        "They lose everything they entered when the connection drops.",
        "Drivers end up writing on paper and typing it in later.",
    ]),
    "MOB-02": ("MOB", [
        "Photo capture with annotations",
        "Attach and mark up photos from the phone",
        "Document scanning in the mobile app",
    ], [
        "They take photos on their own phone and email them, it's a mess.",
        "We need to circle the damage on the photo before submitting.",
        "Paper forms still get scanned at the office later.",
    ]),
    "MOB-03": ("MOB", [
        "Customisable push notifications",
        "Control which push notifications users get",
        "Quiet hours for mobile notifications",
    ], [
        "Users get so many pushes they've turned them all off.",
        "Night-shift staff are being woken up by notifications.",
        "Let each person choose what they're alerted about.",
    ]),
    "MOB-04": ("MOB", [
        "Multi-language support in the mobile app",
        "Spanish and French versions of the app",
        "Localised mobile app",
    ], [
        "Half of our field workforce doesn't read English comfortably.",
        "We're expanding into Quebec and need French.",
        "Supervisors translate instructions on WhatsApp today.",
    ]),
    "MOB-05": ("MOB", [
        "Accessibility: larger fonts and dark mode",
        "Better accessibility in the mobile app",
        "Dark mode for night use",
    ], [
        "Older staff can't read the small text on the phone.",
        "The bright screen is a problem for people working night shifts.",
        "Our accessibility policy requires screen-reader support.",
    ]),
    "MOB-06": ("MOB", [  # cross-cutting with WFL
        "Approve requests from the mobile app",
        "Mobile approvals on the go",
        "One-tap approvals on the phone",
    ], [
        "Managers are on the road all day and approvals wait until they're at a laptop.",
        "Things get stuck for days because the approver is travelling.",
        "I should be able to approve from my phone between meetings.",
    ]),
}

# ---------------------------------------------------------------- companies & people
COMPANY_NAMES = [
    "Northwind Logistics", "Bluepeak Foods", "Cobalt Freight", "Harborline Utilities",
    "Meridian Health Services", "Stonebridge Construction", "Brightwater Retail",
    "Ironleaf Manufacturing", "Silverline Transit", "Redwood Field Services",
    "Clearpath Distribution", "Oakmont Property Group", "Summit Energy Co",
    "Tidewater Marine", "Granite State Waste", "Evergreen Grocers", "Falcon Courier",
    "Keystone Facilities", "Lakeshore Beverages", "Pinecrest Home Care",
    "Riverbend Agriculture", "Copperhill Mining", "Westgate Telecom", "Aurora Pharma Supply",
    "Beacon Security Services", "Crestview Hotels", "Driftwood Rentals", "Elmstreet Bakeries",
    "Foxglove Landscaping", "Goldfield Equipment", "Hillside School District",
    "Juniper Water Authority", "Kingsway Removals", "Lumen Electrical", "Maple Leaf Haulage",
    "Nimbus Cleaning Co", "Orchard Valley Dairy", "Prairie Rail", "Quarry Road Aggregates",
    "Rosewood Senior Living",
]
SEGMENTS = ["Enterprise"] * 10 + ["Mid-Market"] * 16 + ["SMB"] * 14
REGIONS = ["North America", "North America", "North America", "EMEA", "APAC"]
ARR_BANDS = {"Enterprise": ["$500k-1M", "$1M+"], "Mid-Market": ["$100k-250k", "$250k-500k"],
             "SMB": ["<$50k", "$50k-100k"]}
CSMS = ["Rachel Torres", "Ben Adeyemi", "Sofia Lindqvist", "Arjun Mehta", "Hannah Brooks", "Tom Whitaker"]

FIRST = ["Alex", "Jordan", "Sam", "Taylor", "Morgan", "Chris", "Dana", "Jamie", "Pat", "Robin",
         "Lee", "Casey", "Drew", "Kim", "Avery", "Riley", "Quinn", "Jesse", "Noor", "Ravi",
         "Mei", "Carlos", "Fatima", "Olu", "Ingrid", "Hiro", "Lucia", "Tariq", "Grace", "Viktor"]
LAST = ["Patel", "Nguyen", "Smith", "Garcia", "Kowalski", "O'Brien", "Haddad", "Ito", "Silva",
        "Murphy", "Novak", "Mensah", "Larsen", "Romero", "Fischer", "Wright", "Dubois", "Sato"]
TITLES = ["Operations Manager", "IT Director", "Fleet Manager", "Head of Operations",
          "Systems Administrator", "VP Operations", "Field Supervisor", "Finance Manager",
          "BI Lead", "Compliance Officer", "Regional Manager", "Safety Manager"]


def build_companies():
    rows = []
    segs = SEGMENTS[:]
    rng.shuffle(segs)
    for i, name in enumerate(COMPANY_NAMES):
        seg = segs[i]
        contacts = [(f"{rng.choice(FIRST)} {rng.choice(LAST)}", rng.choice(TITLES))
                    for _ in range(rng.randint(1, 3))]
        rows.append({
            "company_id": f"C{i + 1:03d}",
            "company": name,
            "segment": seg,
            "region": rng.choice(REGIONS),
            "arr_band": rng.choice(ARR_BANDS[seg]),
            "csm": CSMS[i % len(CSMS)],
            "_contacts": contacts,
        })
    return rows


# ---------------------------------------------------------------- source formats
SOURCES = ["Product Intake Form", "Call Recording", "NPS"]
SOURCE_WEIGHTS = [0.40, 0.35, 0.25]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
IMPACTS = [
    "Raised during renewal discussion.",
    "Blocking wider rollout to more sites.",
    "Customer says a competitor already offers this.",
    "Causing significant manual effort every week.",
    "Executive sponsor raised it directly.",
    "Nice to have, not urgent.",
    "Compliance / audit requirement.",
]


def form_text(req, quote, impact):
    return (f"Request: {req}. "
            f"Details: Customer reports: \"{quote}\" "
            f"Business impact: {impact}")


def call_text(req, quote, contact, title):
    lead_ins = [
        "Mid-way through the QBR the customer brought up",
        "On the check-in call the customer raised",
        "During the renewal call we discussed",
        "Customer spent most of the call on",
    ]
    return (f"{rng.choice(lead_ins)} {lc(req)}. "
            f"{contact} ({title}): \"{quote}\" "
            f"CSM follow-up: {rng.choice(['logging as a request', 'promised to check the roadmap', 'will share workaround meanwhile', 'asked for examples'])}.")


def nps_text(req, quote):
    score = rng.choices(range(11), weights=[1, 1, 2, 3, 4, 5, 6, 6, 4, 2, 1])[0]
    asks = [
        f"Please add {lc(req)}.",
        f"Would love {lc(req)}.",
        f"Biggest gap for us: {lc(req)}.",
        f"Missing {lc(req)}.",
    ]
    comment = f"{quote} {rng.choice(asks)}" if rng.random() < 0.7 else rng.choice(asks)
    return f"NPS score: {score}/10. Comment: \"{comment}\""


# ---------------------------------------------------------------- main
def main():
    companies = build_companies()

    # Zipf-like theme popularity so a few themes dominate and a long tail is thin
    theme_ids = list(THEMES)
    rng.shuffle(theme_ids)
    weights = [1 / (r + 1) ** 0.9 for r in range(len(theme_ids))]

    # each company cares about a subset of themes (more for Enterprise)
    company_interest = {}
    for c in companies:
        k = {"Enterprise": 10, "Mid-Market": 7, "SMB": 4}[c["segment"]]
        company_interest[c["company_id"]] = set(rng.choices(theme_ids, weights=weights, k=k))
    company_weight = {"Enterprise": 3, "Mid-Market": 2, "SMB": 1}

    start = date(2026, 6, 1)
    raw, key = [], []
    for n in range(N_REQUESTS):
        if n < len(companies):  # every company appears at least once
            c = companies[n]
        else:
            c = rng.choices(companies, weights=[company_weight[x["segment"]] for x in companies])[0]
        theme = rng.choice(sorted(company_interest[c["company_id"]]))
        pl, reqs, quotes = THEMES[theme]
        req, quote = rng.choice(reqs), rng.choice(quotes)
        contact, title = rng.choice(c["_contacts"])
        source = rng.choices(SOURCES, weights=SOURCE_WEIGHTS)[0]
        if source == "Product Intake Form":
            text = form_text(req, quote, rng.choice(IMPACTS))
            submitted_by = c["csm"]
        elif source == "Call Recording":
            text = call_text(req, quote, contact, title)
            submitted_by = c["csm"]
        else:
            text = nps_text(req, quote)
            submitted_by = c["csm"]
        rid = f"R{n + 1:04d}"
        raw.append({
            "raw_id": rid,
            "source": source,
            "received_date": (start + timedelta(days=rng.randint(0, 182))).isoformat(),
            "company": c["company"],
            "requester": contact,
            "requester_title": title,
            "csm": submitted_by,
            "csm_priority": rng.choices(PRIORITIES, weights=[2, 4, 3, 1])[0]
            if source == "Product Intake Form" else "",
            "raw_text": text,
        })
        key.append({"raw_id": rid, "theme_id": theme, "product_line_code": pl,
                    "theme_name": reqs[0]})

    raw.sort(key=lambda r: r["received_date"])

    def write(name, rows, fields):
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in rows:
                w.writerow({k: r[k] for k in fields})

    write("product_lines.csv",
          [dict(zip(["code", "product_line", "lead", "scope"], p)) for p in PRODUCT_LINES],
          ["code", "product_line", "lead", "scope"])
    write("companies.csv", companies,
          ["company_id", "company", "segment", "region", "arr_band", "csm"])
    write("raw_requests.csv", raw, list(raw[0].keys()))
    write("answer_key.csv", key, list(key[0].keys()))
    print(f"wrote {len(raw)} requests, {len(companies)} companies, {len(THEMES)} themes")


if __name__ == "__main__":
    main()
