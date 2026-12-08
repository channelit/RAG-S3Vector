"""Kinds of CSMS messages, recognised from the subject line.

CBP writes CSMS subjects to a few fixed patterns ("ACE Unplanned Outage",
"Resolved - ...", "Harmonized System Update (HSU) 2627", "Information: Quota
Bulletin 26-219 ..."), so the kind of a message can be read off its subject by
code, without a model. The collection summary (summary.py) uses these kinds to
answer "how many outage messages are there?" and "when was the last outage?".

A kind is a fixed category listed here, not an open topic: a question about
any other topic is not answered from these. A message can be of several kinds
(a maintenance notice for an ACE deployment, a webinar on refunds), or of none.

Each entry is (key, name, what it covers, include pattern, exclude pattern).
Patterns are case-insensitive regular expressions searched in the subject. The
key becomes part of a document name, so it is lowercase letters and hyphens.
Check every change against the stored subjects:

    python -m scraper summary --categories             # from S3, writes nothing
    python -m scraper summary --categories --dry-run   # from ./out
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    key: str
    name: str
    covers: str              # one sentence, rendered into the summary documents
    include: re.Pattern
    exclude: re.Pattern | None = None
    incident: bool = False   # notices about one problem come in a series: reported, updates, resolved

    def matches(self, subject: str) -> bool:
        return bool(self.include.search(subject)) and not (self.exclude and self.exclude.search(subject))


_OUTAGE = r"\boutages?\b|\bunavailable\b"

_RAW: list[tuple[str, str, str, str, str | None]] = [
    (
        "outages",
        "System outages",
        "notices that a CBP system such as ACE was down or unavailable (planned or unplanned outages), "
        "with their updates and the notices that the outage was over",
        _OUTAGE,
        None,
    ),
    (
        "service-problems",
        "System slowdowns, delays and processing problems",
        "notices about a CBP system working incorrectly or slowly without being down: slow processing, "
        "degraded performance, delayed notifications or statements, time-out or processing errors, data "
        "that has to be resubmitted, and the notices that the problem was resolved",
        r"slow processing|degradation|\bdelays? in\b|time ?out error|processing issue|statement issue"
        r"|request to resubmit|^\W*resolved\b",
        _OUTAGE,
    ),
    (
        "maintenance",
        "Scheduled system maintenance",
        "announcements of maintenance windows for ACE and other CBP systems, during which they are "
        "unavailable or limited",
        r"maintenance",
        None,
    ),
    (
        "hts-updates",
        "Harmonized System Updates (HSU)",
        "the numbered Harmonized System Update (HSU) notices of changes to the Harmonized Tariff Schedule "
        "(HTS) codes in ACE",
        r"harmonized system update|\bHSU\b",
        None,
    ),
    (
        "quota-bulletins",
        "Quota bulletins",
        "quota bulletins: tariff-rate quota and import limit announcements, allocations and results",
        r"quota bulletin",
        None,
    ),
    (
        "tariffs-duties",
        "Tariff and duty actions",
        "guidance on tariffs and additional duties, such as Section 232, Section 301, Section 338, Section "
        "122 and IEEPA duties, duty offsets, de minimis treatment and trade preference programs",
        r"\bsection (?:122|201|232|301|338)\b|\bIEEPA\b|emergency economic powers|\bduties\b"
        r"|\btariffs?\b(?! (?:code|schedule|rate quota|flagging))|de minimis|duty offset|payment of duty"
        r"|preferential trade",
        r"quota bulletin|refund|\bCAPE\b|error dictionar|error codes?",
    ),
    (
        "refunds",
        "Refunds",
        "electronic refunds, refund claims (including IEEPA refunds through CAPE), and setting up ACH to "
        "receive refunds",
        r"refund|\bCAPE\b",
        None,
    ),
    (
        "forced-labor",
        "Forced labor and withhold release orders",
        "forced labor enforcement: withhold release orders (WROs), the Uyghur Forced Labor Prevention Act "
        "(UFLPA), and the Forced Labor Portal",
        r"forced labor|withhold release|\bWROs?\b|\bUFLPA\b|uyghur",
        None,
    ),
    (
        "partner-agencies",
        "Partner government agency (PGA) requirements",
        "requirements of other agencies that CBP enforces at import or export, such as FDA, USDA, APHIS, "
        "NOAA Fisheries, CPSC, DEA, Fish and Wildlife and DDTC, including their PGA message sets and "
        "flags",
        r"\bPGA\b|partner government|\bFDA\b|\bUSDA\b|\bAPHIS\b|\bNOAA\b|national marine fisheries"
        r"|\bCPSC\b|consumer product safety|drug enforcement|\bDEA\b|fish and wildlife|\bDDTC\b"
        r"|agricultural marketing service",
        None,
    ),
    (
        "technical-documents",
        "Technical documents and error codes",
        "updates to the technical specifications for filing electronically: CATAIR chapters, "
        "implementation guides, AESTIR and CAMIR appendices, error dictionaries and error codes, "
        "condition codes, and the ACE development and deployment schedule",
        r"\bCATAIRs?\b|implementation guides?\b|\bIGs?\b|\bAESTIR\b|\bCAMIR\b|error dictionar|error codes?"
        r"|\berror validations?\b|\bappendix\b|condition codes|deployment schedule\b",
        None,
    ),
    (
        "deployments",
        "ACE deployments and new features",
        "new ACE functions and changes to ACE, and when they are deployed to the certification (CERT) or "
        "production (PROD) environment",
        r"\bdeploy|\bCERT\)|\bin CERT\b|\bACE CERT\b|\bCERT (?:environment|testing|date)\b"
        r"|certification environment|\bin PROD\b|now available in ace|new feature|enhancement|coming soon"
        r"|ace portal(?::| update| feature| application| account application)|option now available"
        r"|new ach debit option|new .{0,40}status will",
        r"maintenance|deployment schedule\b",
    ),
    (
        "webinars-events",
        "Webinars, support calls, training and surveys",
        "webinars, trade support calls, training, registration for events, and surveys of ACE or CSMS "
        "users",
        r"webinar|support call|training|survey|feedback|\bregist(?:er|ration)\b",
        r"broker license exam",
    ),
    (
        "brokers",
        "Customs brokers",
        "customs broker licensing, the broker license exam (CBLE), permit user fees and continuing "
        "education",
        r"\bbrokers?\b|\bCBLE\b|permit user fee",
        None,
    ),
]

for _key, *_ in _RAW:
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", _key):
        raise ValueError(f"Category key {_key!r} must be lowercase letters and single hyphens")

_INCIDENTS = {"outages", "service-problems"}

CATEGORIES: list[Category] = [
    Category(
        key=key,
        name=name,
        covers=covers,
        include=re.compile(include, re.IGNORECASE),
        exclude=re.compile(exclude, re.IGNORECASE) if exclude else None,
        incident=key in _INCIDENTS,
    )
    for key, name, covers, include, exclude in _RAW
]

# Notices that follow up an earlier one. Shown next to incident messages so an
# answer can say whether the latest outage was reported, updated or over.
_STATUS = [
    ("resolved", re.compile(r"^\W*resolved\b|\bcompleted\W*$", re.IGNORECASE)),
    ("update", re.compile(r"^\W*update\b|^\W*updated\b", re.IGNORECASE)),
]


def categorize(subject: str) -> list[str]:
    """Keys of every kind the subject matches, in CATEGORIES order."""
    return [c.key for c in CATEGORIES if c.matches(subject)]


def notice_status(subject: str) -> str:
    """'resolved', 'update' or 'reported': where a notice stands in an incident."""
    for status, pattern in _STATUS:
        if pattern.search(subject):
            return status
    return "reported"
