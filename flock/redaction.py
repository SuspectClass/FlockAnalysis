"""Field-aware, local PII redaction for Flock input CSV exports.

Policy intentionally scans only selected person-bearing/free-text fields.
Structured case, organization, network, timestamp, and state fields remain
unchanged. The module never logs source text or detected values.
"""

from __future__ import annotations

import csv
import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Protocol, Sequence

REDACTION = "[REDACTED]"
DETAIL_FIELD = re.compile(r"(?im)^\s*([A-Za-z][A-Za-z0-9 _/#-]{0,40})\s*:[ \t]*")
LABELLED_LICENSE_VALUE = re.compile(r"(?i)(?<=License: )[A-Z0-9]{5,8}\b")
LICENSE_CUE_VALUE = re.compile(
    r"(?i)\b(?:license\s+plate|license|plate|registration)\s*(?:no\.?|#|:|is|=)?\s*"
    r"((?=[A-Z0-9]{5,8}\b)(?=[A-Z0-9]*[A-Z])(?=[A-Z0-9]*\d)[A-Z0-9]{5,8})\b"
)
DOB_CUE = re.compile(r"(?i)\b(?:dob|d\s*\.?\s*o\s*\.?\s*b\s*\.?|date\s+of\s+birth|birth(?:day|date)?|bday|born)\b")
DOB_ABBREVIATION = re.compile(r"(?i)\bd\s*\.?\s*o\s*\.?\s*b\s*\.?")
CLAUSE_BOUNDARY = re.compile(r"[.;?!\n]")
DATE_VALUE_PATTERN = re.compile(
    r"(?ix)\b(?:"
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|20\d{2}-\d{2}-\d{2}|"
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{2,4})?|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|"
    r"apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{2,4}"
    r")\b"
)


def _dob_cue_in_clause(text: str, *, last_clause: bool) -> bool:
    """Find a DOB cue in a clause while treating abbreviation dots as part of the cue."""
    normalized = DOB_ABBREVIATION.sub(lambda match: match.group().replace(".", ""), text)
    clauses = CLAUSE_BOUNDARY.split(normalized)
    clause = clauses[-1] if last_clause else clauses[0]
    return bool(DOB_CUE.search(clause))
ADDRESS_PATTERN = re.compile(
    r"(?ix)\b(?:"
    r"p\s*\.?\s*o\s*\.?\s*box\s+\d{1,8}"
    r"|\d{1,6}\s+(?:(?:north|south|east|west|n|s|e|w|ne|nw|se|sw)\.?\s+)?"
    r"[A-Z0-9][\w.'’-]*(?:\s+[A-Z0-9][\w.'’-]*){0,4}\s+"
    r"(?:street|st\.?|avenue|ave\.?|road|rd\.?|drive|dr\.?|boulevard|blvd\.?|"
    r"lane|ln\.?|court|ct\.?|circle|cir\.?|highway|hwy\.?|place|pl\.?|"
    r"parkway|pkwy\.?|terrace|ter\.?|trail|trl\.?|way)"
    r"(?:\s+(?:apt\.?|suite|unit|\#)\s*[A-Z0-9-]+)?"
    r"(?:,\s*[A-Z][A-Za-z .'-]{1,40})?"
    r"(?:,\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?)?"
    r")\b"
)
CONTEXTUAL_PERSON_PATTERN = re.compile(
    r"(?i:\b(?:victim|suspect|person(?: named)?|named|look(?:ing)? for|search for)\s+)"
    r"(?:(?:Mr|Mrs|Ms|Dr)\.?\s+)?"
    r"([A-Z][a-z]+(?:[-'][A-Z][a-z]+)?\s+[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?"
    r"(?:\s+[A-Z][a-z]+)?)\b"
)
REASON_SUFFIX_PERSON_PATTERN = re.compile(
    r"(?m)\s-\s*"
    r"([A-Z][a-z]+(?:[-'][A-Z][a-z]+)?\s+[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?"
    r"(?:\s+[A-Z][a-z]+)?)"
    r"(?=\s+(?i:threats?|harassment)\b|\s*$)"
)
RANKED_PERSON_PATTERN = re.compile(
    r"(?i:\b(?:det(?:ective)?|sgt|sergeant|lt|lieutenant|cpl|corporal|capt|captain|dep|deputy|trooper)\.?\s+)"
    r"(?P<name>(?:[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?|[A-Z]{2,})"
    r"(?:\s+(?:[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?|[A-Z]{2,})){0,2})\b"
)
# Reviewed exact values that the statistical detector missed. Keep this list
# short and scoped to person-bearing free-text fields; add entries only after
# review to avoid masking ordinary words that happen to be names.
KNOWN_PII_BLOCKLIST = (
    ("Llovio", "PERSON"),
    ("Comac", "PERSON"),
    ("JAMEL JOY", "PERSON"),
    ("Therese Calo", "PERSON"),
    ("Damon Walker", "PERSON"),
    ("627 Raymond", "ADDRESS"),
)
KNOWN_PII_BLOCKLIST_PATTERN = re.compile(
    r"(?<!\w)(?:" + "|".join(
        re.escape(value) for value, _ in sorted(KNOWN_PII_BLOCKLIST, key=lambda item: -len(item[0]))
    ) + r")(?!\w)",
    re.IGNORECASE,
)
# Non-PII phrases used in standardized Reason labels. A detector span is
# exempted only when all its words can be composed from these reviewed phrases;
# combinations and new suffixes do not need their own exact full-value entry.
REASON_NON_PII_PHRASES = {
    # Additional Reason phrases hand-reviewed by the user during output spot-checks.
    "order violation", "arrest", "vehicle search", "cut down", "animal abuse",
    "active incident", "warrant", "detroit highwaymen", "investigation atten",
    "victim", "damage", "hit skip vehicle", "left scene", "pedestrian", "driver",
    "crash", "crim", "of interest", "homicide vehicle", "criminal justice intel",
    "weapons run", "alcohol theft", "boat larceny report", "academy sports",
    "assist other agency", "serve", "missing endangered", "hasnt returned home",
    "john doe", "biploar", "time line", "flash lookout", "suspect veh",
    "stolen veh report", "stolen vehicle report", "whi kia forte", "showing offline",
    "parts thereof", "overdue motorist", "exotic dancer", "non compliant sex",
    "witness locate", "econo lodge", "warrant service", "dv agg",
    "possibly being followed", "locate wanted person", "felony capias arrest",
    "flock", "kia soul", "vehicle plate search", "dangerous", "find suspect",
    "traffic incident", "season", "trespass general", "active warrant",
    "match vehicle confirmation", "wanton endangerment", "vehicle possible",
    "straw purchases", "spotlighting offense",
    # Reason categories.
    "homicide poi", "wb package theft", "flock mdop", "narcotic investigation",
    "rtf vehicle", "credit card fraud", "darker skin tone", "felony fraud warrants",
    "space cadet", "robbery suspect", "wildlife commercial",
    "suspect identification", "communications center",
    "fled scene", "assault susp", "strangulation wyoming",
    "crim reck", "wanted fugitive",
    # Additional exact values from the original reviewed Reason-label list.
    "felonious assault", "stolen property", "malicious mischief", "stolen veh",
    "misch", "gross misdemeanor", "stolen mv", "felony crim damage",
    "check fraud", "driver damage", "marijuana case", "felony fleeing",
    "cherokee nc", "drop", "bulletin fraud bolo", "cc fraud", "stolen cc",
    "felony hit", "run vehicle", "run crash invest", "murder invest",
    "hunman trafficking", "toll violations", "alert felony",
    "stolen truck trailer case", "jewel", "uhaul", "publix thefts",
    "runaway juv", "whi",
    "disorderly conduct disturbance", "stolen property offenses",
    "criminal motor vehicle offense", "road rage", "reckless driving",
    "juvenile delinquency", "motor vehicle theft", "arson", "sex offenses",
    "drugs narcotics", "wanted person arrest warrant fugitive",
    "assault battery offenses", "robbery", "hit and run", "car accident",
    "homicide death investigation", "traffic infraction",
    "financial crime embezzlement fraud", "weapons offense guns shots fired",
    "burglary breaking entering", "obstructing the police fleeing eluding",
    "destruction damage vandalism of property", "threats harassment",
    "missing endangered person runaway", "human trafficking", "welfare check",
    "larceny theft offenses", "city planning traffic analysis", "kidnapping abduction",
    "child abuse neglect", "gambling illegal casino", "illegal dumping",
    # Common reason and purpose suffixes.
    "criminal investigation", "criminal justice purpose", "criminal justice",
    "police investigation", "general search", "ongoing criminal investigation",
    "ongoing investigation", "investigation", "criminal interdiction",
    "interdiction investigation", "traffic investigation", "crash investigation",
    "traffic stop", "commercial vehicle violation", "suspicious", "suspicious vehicle",
    "suspect vehicle", "identify suspect vehicle", "identify vehicle",
    "property crime", "property crimes", "crimes against property",
    "crime against person", "crimes against person", "wanted person", "wanted subject",
    "fugitive investigation", "warrant investigation", "outstanding warrant",
    "violent crime", "criminal case", "case number", "missing person",
    "runaway juvenile", "person who has gone missing", "silver alert", "welfare info",
    "stolen", "stolen vehicle", "stolen license plate", "stolen plate", "stolen trailer",
    "retail fraud", "retail theft", "operation berry picker", "operations berry picker",
    "theft", "theft suspect", "unauthorized use", "domestic battery", "domestic agg",
    "felony investigation", "elder fraud", "dangerous drugs", "drug trafficking",
    "drug offense", "drug investigation", "narcotics investigation", "narcotics interdiction",
    "law enforcement", "crimes against society", "firearms investigation", "shots fired",
    "hit skip", "prowling", "suspicious activity", "fleeing", "evading", "traffic",
    "child sexual exploitation", "child related offense", "child molest", "indecent exposure",
    "prostitution", "trafficking", "unlawful photography", "sex offense", "sex offenses csc",
    "rape", "csam", "csc", "b m", "driving under the influence", "under the influence", "dui", "dwi",
    "owi", "ovi", "reckless", "incl", "invest", "inv", "leo", "info", "other",
    "not applicable", "counterfeiting forgery", "terrorism terroristic threats",
    "gross litering", "gross littering", "weigh station duties", "b m darker skin tone",
}
REASON_NON_PII_PHRASE_TOKENS = tuple(
    tuple(re.findall(r"[a-z0-9]+", phrase.casefold()))
    for phrase in REASON_NON_PII_PHRASES
)

# Case references and short reason codes in the audit Reason field are not PII.
# Scope these exemptions to observed formats and codes rather than treating
# every short alphanumeric token as safe (which could include a plate).
REASON_CASE_REFERENCE = re.compile(
    r"(?i)\b(?:"
    r"ME-\d{2}-\d{6}|(?:\d{2}|20\d{2})-\d{5,8}|"
    r"CT\s*-\s*\d{6,10}|MPPAT-\d{2}-\d{5,9}|NPD\d{4}[A-Z0-9-]*|"
    r"(?:WAT|IP|CFS)\d{5,}|P(?:26-)?\d{5,}|SW-26-\d{4,}|WB26-\d{4,}|"
    r"GK\d{5,}|E\d{3}-\d{5,}|X26-\d{4,}|BN\d{5,}|"
    r"SJSO26CAD\d{6,}|2026FAT\d{4,}"
    r")\b"
)
REASON_SHORT_CODE_VALUES = {
    "ra", "atl", "mnp", "vctf", "s17", "s30", "iad", "cwb", "poi", "sus",
    "s10", "t17", "s3", "s40", "s39", "s22", "s88", "s50", "s82", "s77",
    "s12", "s31", "s1", "t81", "s11", "s8", "s45", "s25", "s24", "s21",
    "s65", "s9", "s23", "s13", "s56", "s18", "s48", "s99", "n3", "x50",
    "x32", "x92", "k95", "m10", "s7", "siuinv", "fsgi", "cdp", "rtic",
    "cri", "bolo", "bol", "udaa", "leo",
}
REASON_SHORT_CODES = re.compile(
    r"(?i)\b(?:" + "|".join(re.escape(code) for code in sorted(REASON_SHORT_CODE_VALUES)) + r")\b"
)
REASON_SHORT_ALPHANUMERIC_CODE = re.compile(
    r"(?i)\b(?=[\w]{1,6}\b)(?=[\w]*[a-z])\w{1,3}\d{1,3}\b"
)
US_STATE_FIELDS = {
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
    "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
    "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana",
    "maine", "maryland", "massachusetts", "michigan", "minnesota",
    "mississippi", "missouri", "montana", "nebraska", "nevada",
    "new hampshire", "new jersey", "new mexico", "new york",
    "north carolina", "north dakota", "ohio", "oklahoma", "oregon",
    "pennsylvania", "rhode island", "south carolina", "south dakota",
    "tennessee", "texas", "utah", "vermont", "virginia", "washington",
    "west virginia", "wisconsin", "wyoming", "district of columbia",
}
EMPLOYEE_NAME_PATTERN = re.compile(
    r"\b[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?"
    r"(?:\s+[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?){1,2}\b"
)
EMPLOYEE_TOKEN_PATTERN = re.compile(r"\b[A-Z][a-z]+\b")

# Comprehend and broad whole-record NER produced noisy organization/case hits.
# Only these individual-bearing values are sent through Presidio.
DETAIL_PERSON_FIELDS = {"name", "account contact", "contact name"}
DETAIL_DIRECT_FIELDS = {
    "license", "license plate", "email", "email address", "phone", "phone number",
    "address", "date of birth", "dob", "d.o.b.",
}
DETAIL_TEXT_FIELDS = {"reason", "text prompt", "prompt", "description", "notes"}
DETAIL_SKIP_FIELDS = {
    "case", "case #", "case number", "expiry", "expiration", "consolidated",
    "network", "network name", "receiving organization", "organization", "state",
    "reset user", "user", "event id", "timestamp",
    "camera names", "hotlist name", "deleted plates", "recipient organizations",
    "permissions not available for request", "audience roles",
}


@dataclass(frozen=True)
class RedactionResult:
    text: str
    counts: Counter[str]


class AnalyzerResult(Protocol):
    start: int
    end: int
    entity_type: str
    score: float


class Analyzer(Protocol):
    def analyze(
        self, *, text: str, language: str, entities: list[str], context: list[str]
    ) -> Sequence[AnalyzerResult]: ...


# Event-log users that are accounts, not people (Flock's own staff), kept as they are when people are pseudonymized.
SERVICE_ACCOUNT = re.compile(r"(?i)\bflock\b")
# Detail fields that hold a person's name; with people pseudonymized they are replaced like "User".
PERSON_NAME_DETAIL_KEYS = {"reset user", "firstname", "first name", "lastname", "last name"}
PSEUDONYM = re.compile(r"Officer-[0-9a-f]{10}")
# Detail fields that never hold a person, so known names are not looked for in them.
NO_PERSON_DETAIL_KEYS = {"receiving organization", "network name", "permissions", "event id", "timestamp", "state"}
# Fields where a hotlist or list is named after a person, often by surname alone.
SURNAME_DETAIL_KEYS = {"hotlist name", "name"}


@dataclass
class Redactor:
    analyzer: Analyzer
    # When set, people are replaced by a salted hash of their name (see ``person_id``). Optional: the report
    # for one locality may need it where another does not.
    pseudonym_salt: str | None = None
    # Full names of the people seen in the files being redacted (see ``learn_people``), by lowercase name.
    known_people: dict[str, str] = field(default_factory=dict, init=False, repr=False)
    _user_aliases: dict[str, str] = field(default_factory=dict, init=False, repr=False)
    _user_initial_counts: Counter[str] = field(default_factory=Counter, init=False, repr=False)

    @classmethod
    def create(cls, pseudonym_salt: str | None = None) -> "Redactor":
        try:
            import tldextract
            from presidio_analyzer import AnalyzerEngine
            from presidio_analyzer.nlp_engine import NlpEngineProvider
        except ImportError as exc:
            raise RuntimeError("Install the optional redaction group and en_core_web_sm") from exc
        # Prevent Presidio's email recognizer from fetching a public suffix list.
        # tldextract exposes a wrapped function here; Presidio accepts the callable
        # extractor instance too. Preserve this offline-only replacement.
        # setattr, not assignment, so mypy needs no ignore whether or not tldextract is installed.
        setattr(tldextract, "extract", tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None))
        nlp_engine = NlpEngineProvider(
            nlp_configuration={
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
            }
        ).create_engine()
        return cls(AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["en"]), pseudonym_salt)

    def _pii_spans(
        self,
        text: str,
        *,
        person: bool,
        date_mode: str,
        context: list[str] | None = None,
    ) -> list[tuple[int, int, str]]:
        if not text.strip():
            return []
        entities = [
            "EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "US_ITIN", "US_PASSPORT",
            "US_DRIVER_LICENSE", "CREDIT_CARD", "PERSON", "ORGANIZATION", "LOCATION",
        ]
        results = self.analyzer.analyze(text=text, language="en", entities=entities, context=context or ["victim", "suspect", "person", "name", "search for", "look for"])
        spans: list[tuple[int, int, str]] = []
        ranked_names = list(RANKED_PERSON_PATTERN.finditer(text)) if person else []
        organization_spans = [
            (result.start, result.end) for result in results if result.entity_type == "ORGANIZATION"
        ]
        for result in results:
            if result.entity_type in {"ORGANIZATION", "LOCATION"}:
                continue
            if result.entity_type == "PERSON":
                if not person or any(result.start < end and result.end > start for start, end in organization_spans):
                    continue
                # The model sometimes labels the rank title itself as a person.
                # The explicit rank rule below handles the following name.
                if any(result.start < match.start("name") and result.end > match.start() for match in ranked_names):
                    continue
                tokens = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'’.-]*", text[result.start:result.end].strip(" .,'\""))
                if not 1 <= len(tokens) <= 4 or any(not token[0].isupper() for token in tokens):
                    continue
                if len(tokens) == 1 and tokens[0].isupper() and 2 <= len(tokens[0]) <= 5:
                    continue
            spans.append((result.start, result.end, result.entity_type))
        spans.extend((match.start("name"), match.end("name"), "PERSON") for match in ranked_names)
        if person:
            blocklist_kinds = {value.casefold(): kind for value, kind in KNOWN_PII_BLOCKLIST}
            spans.extend(
                (match.start(), match.end(), blocklist_kinds[match.group().casefold()])
                for match in KNOWN_PII_BLOCKLIST_PATTERN.finditer(text)
            )
        if date_mode != "none":
            for match in DATE_VALUE_PATTERN.finditer(text):
                before = text[max(0, match.start() - 80):match.start()]
                after = text[match.end():min(len(text), match.end() + 80)]
                if (
                    date_mode == "all"
                    or _dob_cue_in_clause(before, last_clause=True)
                    or _dob_cue_in_clause(after, last_clause=False)
                ):
                    spans.append((match.start(), match.end(), "DATE_TIME_IN_REASON"))
        if person:
            spans.extend((m.start(1), m.end(1), "PERSON") for m in CONTEXTUAL_PERSON_PATTERN.finditer(text))
        spans.extend((m.start(1), m.end(1), "LICENSE_PLATE") for m in LICENSE_CUE_VALUE.finditer(text))
        spans.extend((m.start(), m.end(), "ADDRESS") for m in ADDRESS_PATTERN.finditer(text))
        return spans

    @staticmethod
    def _is_reason_dropdown_hit(candidate: str) -> bool:
        if DOB_CUE.search(candidate):
            return True
        normalized = " ".join(re.findall(r"[a-z0-9]+", candidate.casefold()))
        if normalized in REASON_SHORT_CODE_VALUES or REASON_SHORT_ALPHANUMERIC_CODE.fullmatch(normalized):
            return True

        words = normalized.split()
        if not words:
            return False
        reachable = {len(words)}
        for start_index in range(len(words) - 1, -1, -1):
            if any(
                words[start_index:start_index + len(phrase)] == list(phrase)
                and start_index + len(phrase) in reachable
                for phrase in REASON_NON_PII_PHRASE_TOKENS
            ):
                reachable.add(start_index)
        return 0 in reachable

    @staticmethod
    def _apply(text: str, spans: Iterable[tuple[int, int, str]]) -> RedactionResult:
        valid = sorted(
            ((start, end, kind) for start, end, kind in spans if 0 <= start < end <= len(text)),
            key=lambda item: (item[0], item[1]),
        )
        if not valid:
            return RedactionResult(text, Counter())
        merged: list[tuple[int, int, set[str]]] = []
        for start, end, kind in valid:
            if merged and start <= merged[-1][1]:
                old_start, old_end, kinds = merged[-1]
                merged[-1] = (old_start, max(old_end, end), kinds | {kind})
            else:
                merged.append((start, end, {kind}))
        output = text
        counts: Counter[str] = Counter()
        for start, end, kinds in reversed(merged):
            output = output[:start] + REDACTION + output[end:]
            for kind in kinds:
                counts[kind] += 1
        return RedactionResult(output, counts)

    def redact_text(self, text: str, *, field: str, date_mode: str = "none") -> RedactionResult:
        """Redact only the requested person-bearing/free-text field."""
        spans = self._pii_spans(text, person=True, date_mode=date_mode, context=["victim", "suspect", "person", "name", "search for", "look for", "named"])
        if field.strip().casefold() == "reason":
            non_pii_codes = [
                (match.start(), match.end())
                for pattern in (REASON_CASE_REFERENCE, REASON_SHORT_CODES, REASON_SHORT_ALPHANUMERIC_CODE)
                for match in pattern.finditer(text)
            ]
            spans = [
                (start, end, kind)
                for start, end, kind in spans
                if not (
                    kind in {"US_DRIVER_LICENSE", "US_SSN", "US_ITIN", "US_PASSPORT", "CREDIT_CARD"}
                    and any(code_start <= start and end <= code_end for code_start, code_end in non_pii_codes)
                )
            ]
            spans = [
                (start, end, kind) for start, end, kind in spans
                if kind != "PERSON" or not self._is_reason_dropdown_hit(text[start:end])
            ]
            spans.extend(
                (m.start(1), m.end(1), "PERSON")
                for m in REASON_SUFFIX_PERSON_PATTERN.finditer(text)
                if not self._is_reason_dropdown_hit(m.group(1))
            )
        return self._apply(text, spans)

    def event_detail_spans(self, details: str, *, entity_type: str = "") -> list[tuple[int, int, str, str]]:
        """Return absolute spans with their containing field for review tooling."""
        matches = list(DETAIL_FIELD.finditer(details))
        if not matches:
            # Unknown layouts are treated as free text to avoid silently skipping PII.
            return [(a, b, kind, "Entity Details") for a, b, kind in self._pii_spans(details, person=True, date_mode="dob_context")]
        spans: list[tuple[int, int, str, str]] = []
        for match in LABELLED_LICENSE_VALUE.finditer(details):
            key_match = next((field for field in reversed(matches) if field.start() <= match.start()), None)
            spans.append((match.start(), match.end(), "LICENSE_PLATE", key_match.group(1).strip() if key_match else "License"))
        if details[:matches[0].start()].strip():
            spans.extend((a, b, kind, "preamble") for a, b, kind in self._pii_spans(details[:matches[0].start()], person=True, date_mode="none"))
        for index, match in enumerate(matches):
            key = match.group(1).strip().lower()
            value_start = match.end()
            value_end = matches[index + 1].start() if index + 1 < len(matches) else len(details)
            value = details[value_start:value_end]
            if key in DETAIL_SKIP_FIELDS or key in US_STATE_FIELDS:
                continue
            if key == "audience users":
                spans.extend((value_start + a, value_start + b, kind, key) for a, b, kind in self._pii_spans(value, person=False, date_mode="none"))
                continue
            if entity_type.strip().casefold() == "user" and key == "name":
                continue
            if entity_type.strip().casefold() == "role" and key == "name":
                continue
            if key in DETAIL_DIRECT_FIELDS:
                if value.strip():
                    left = len(value) - len(value.lstrip())
                    right = len(value.rstrip())
                    kind = {
                        "license": "LICENSE_PLATE", "license plate": "LICENSE_PLATE",
                        "email": "EMAIL_ADDRESS", "email address": "EMAIL_ADDRESS",
                        "phone": "PHONE_NUMBER", "phone number": "PHONE_NUMBER",
                        "address": "ADDRESS", "date of birth": "DATE_TIME_IN_REASON",
                        "dob": "DATE_TIME_IN_REASON", "d.o.b.": "DATE_TIME_IN_REASON",
                    }[key]
                    spans.append((value_start + left, value_start + right, kind, key))
                continue
            if key in DETAIL_PERSON_FIELDS:
                spans.extend((value_start + a, value_start + b, kind, key) for a, b, kind in self._pii_spans(value, person=True, date_mode="none", context=["name", "person", "hotlist"]))
                continue
            if key in DETAIL_TEXT_FIELDS:
                # The current event-log export has only the three previously
                # reviewed date values in Reason, all DOB-like. Scope all dates
                # to that field; audit Reasons use narrower DOB-cue filtering.
                date_mode = "all" if key == "reason" else "dob_context" if key in {"text prompt", "prompt"} else "none"
                found = self._pii_spans(value, person=True, date_mode=date_mode, context=["victim", "suspect", "person", "name", "search for", "look for", "named"])
                if key == "reason":
                    found = [
                        (a, b, kind) for a, b, kind in found
                        if kind != "PERSON" or not self._is_reason_dropdown_hit(value[a:b])
                    ]
                spans.extend((value_start + a, value_start + b, kind, key) for a, b, kind in found)
                if key == "reason":
                    spans.extend(
                        (value_start + m.start(1), value_start + m.end(1), "PERSON", key)
                        for m in REASON_SUFFIX_PERSON_PATTERN.finditer(value)
                        if not self._is_reason_dropdown_hit(m.group(1))
                    )
                continue
            # Unknown field names are reviewed as text, except clearly structural
            # keys. This makes new export fields fail toward masking, not exposure.
            spans.extend((value_start + a, value_start + b, kind, key) for a, b, kind in self._pii_spans(value, person=True, date_mode="none"))
        return spans

    def person_id(self, value: str) -> str:
        """A stable ID for a person's name: the same name always gives the same ID, in every file.

        It is the first ten hex digits of SHA-1 over the secret salt and the name with spacing and case
        normalized. Without the salt, anyone could hash a list of staff names and match the IDs, so the
        salt stays out of the repository and out of the published data.
        """
        if self.pseudonym_salt is None:
            raise ValueError("person_id needs a pseudonym salt")
        key = " ".join(value.split()).casefold()
        return "Officer-" + hashlib.sha1(f"{self.pseudonym_salt}\0{key}".encode("utf-8")).hexdigest()[:10]

    def learn_people(self, names: Iterable[str]) -> None:
        """Remember these full names, so they are replaced wherever they appear in event details."""
        for name in names:
            name = " ".join(name.split())
            if len(name.split()) >= 2 and not SERVICE_ACCOUNT.search(name) and not PSEUDONYM.fullmatch(name):
                self.known_people[name.casefold()] = name

    def _replace_known_people(self, details: str) -> str:
        """Replace known full names, and in hotlist-name fields a known surname, with person IDs."""
        if not self.known_people:
            return details
        full = sorted(self.known_people.values(), key=len, reverse=True)
        full_pattern = re.compile(r"(?<![\w-])(?:" + "|".join(r"\s+".join(map(re.escape, n.split())) for n in full) + r")(?![\w-])", re.I)
        surnames: dict[str, list[str]] = {}
        for name in full:
            surnames.setdefault(name.split()[-1].casefold(), []).append(name)
        # A surname shared by several people cannot say which one, so it gets an ID of its own.
        by_surname = {surname: names[0] if len(names) == 1 else surname for surname, names in surnames.items()}
        surname_pattern = re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, by_surname)) + r")(?![\w-])", re.I)
        lines = []
        for line in details.split("\n"):
            key, sep, value = line.partition(":")
            key_name = key.strip().casefold()
            if sep and key_name in NO_PERSON_DETAIL_KEYS:
                lines.append(line)
                continue
            value = full_pattern.sub(lambda m: self.person_id(m.group()), value if sep else line)
            if sep and key_name in SURNAME_DETAIL_KEYS:
                value = surname_pattern.sub(lambda m: self.person_id(by_surname[m.group().casefold()]), value)
            lines.append(key + sep + value if sep else value)
        return "\n".join(lines)

    def pseudonymize_row(self, row: dict[str, str]) -> Counter[str]:
        """With people pseudonymized, replace the searcher or event user in an audit or event-log row, in place.

        The `Name` and `User` columns become person IDs (Flock's own service accounts are kept) and the
        `Case #` column is masked, as the Department itself masked it in some exports.
        """
        counts: Counter[str] = Counter()
        if self.pseudonym_salt is None:
            return counts
        for column in list(row):
            normalized = column.strip().casefold()
            value = (row[column] or "").strip()
            if not value or set(value) == {"*"}:
                continue
            if normalized in {"name", "user"} and not SERVICE_ACCOUNT.search(value):
                row[column] = self.person_id(value)
                counts["PSEUDONYMIZED_USER"] += 1
            elif normalized == "case #":
                row[column] = "***"
                counts["CASE_NUMBER"] += 1
        return counts

    def _user_alias(self, value: str) -> str:
        normalized = " ".join(value.split())
        key = normalized.casefold()
        if self.pseudonym_salt is not None:
            return normalized if PSEUDONYM.fullmatch(normalized) else self.person_id(normalized)
        if key in self._user_aliases:
            return self._user_aliases[key]
        words = re.findall(r"[A-Za-zÀ-ÖØ-ö-ÿ]+", normalized)
        if len(words) >= 2:
            initials = (words[0][0] + words[-1][0]).upper()
        elif words:
            initials = words[0][:2].upper()
        else:
            initials = "EMP"
        self._user_initial_counts[initials] += 1
        alias = f"{initials}{self._user_initial_counts[initials]}"
        self._user_aliases[key] = alias
        return alias

    def _pseudonymize_user_list(self, value: str) -> tuple[str, int]:
        if self.pseudonym_salt is not None:  # a comma-separated list of full names
            items = [item.strip() for item in value.split(",") if item.strip()]
            return ", ".join(self._user_alias(item) for item in items), len(items)
        matches = list(EMPLOYEE_NAME_PATTERN.finditer(value))
        occupied = [(match.start(), match.end()) for match in matches]
        for match in EMPLOYEE_TOKEN_PATTERN.finditer(value):
            if not any(start <= match.start() and match.end() <= end for start, end in occupied):
                matches.append(match)
        result = value
        for match in reversed(matches):
            alias = self._user_alias(match.group())
            result = result[:match.start()] + alias + result[match.end():]
        return result, len(matches)

    def redact_event_details(self, details: str, *, entity_type: str = "") -> RedactionResult:
        """Redact recognized values in key/value Entity Details blocks."""
        pseudonymized = self._replace_known_people(details) if self.pseudonym_salt is not None else details
        pseudonym_count = 0
        matches = list(DETAIL_FIELD.finditer(pseudonymized))
        for index, match in reversed(list(enumerate(matches))):
            key = match.group(1).strip().casefold()
            is_user_entity_name = entity_type.strip().casefold() == "user" and key == "name"
            is_person_name = self.pseudonym_salt is not None and key in PERSON_NAME_DETAIL_KEYS
            if key != "user" and key != "audience users" and not is_user_entity_name and not is_person_name:
                continue
            end = matches[index + 1].start() if index + 1 < len(matches) else len(pseudonymized)
            value = pseudonymized[match.end():end]
            left = len(value) - len(value.lstrip())
            right = len(value.rstrip())
            if right <= left:
                continue
            start = match.end() + left
            stop = match.end() + right
            if key == "audience users":
                alias, aliases = self._pseudonymize_user_list(value[left:right])
                pseudonym_count += aliases
            else:
                alias = self._user_alias(value[left:right])
                pseudonym_count += 1
            pseudonymized = pseudonymized[:start] + alias + pseudonymized[stop:]
        spans = self.event_detail_spans(pseudonymized, entity_type=entity_type)
        ids = [m.span() for m in PSEUDONYM.finditer(pseudonymized)]
        result = self._apply(pseudonymized, ((start, end, kind) for start, end, kind, _ in spans
                                             if not any(start < b and a < end for a, b in ids)))
        if pseudonym_count:
            result.counts["PSEUDONYMIZED_USER"] += pseudonym_count
        return result

    def redact_audit_row(self, row: dict[str, str]) -> tuple[dict[str, str], Counter[str]]:
        redacted = dict(row)
        counts: Counter[str] = Counter()
        normalized_columns = {column.strip().casefold(): column for column in redacted}
        plate_column = normalized_columns.get("license plate")
        if plate_column and (redacted[plate_column] or "").strip():
            redacted[plate_column] = REDACTION
            counts["LICENSE_PLATE"] += 1
        for normalized in ("reason", "text prompt"):
            column = normalized_columns.get(normalized)
            if column:
                result = self.redact_text(redacted[column] or "", field=normalized, date_mode=("dob_context" if normalized in {"reason", "text prompt"} else "none"))
                redacted[column] = result.text
                counts.update(result.counts)
        return redacted, counts


def learn_people_from_csv(path: Path, redactor: Redactor) -> None:
    """Tell a pseudonymizing redactor which people a file names: its Name and User columns and the names in event details.

    Call it for every file to be redacted before redacting any of them, so a name found in one file is
    replaced in all of them.
    """
    if redactor.pseudonym_salt is None:
        return
    names: set[str] = set()
    with Path(path).open(newline="", encoding="utf-8-sig") as src:
        for row in csv.DictReader(src):
            columns = {column.strip().casefold(): column for column in row}
            for key in ("name", "user"):
                if key in columns:
                    names.add((row[columns[key]] or "").strip())
            if "entity details" in columns:
                entity_type = (row.get(columns.get("entity type", ""), "") or "").strip().casefold()
                for line in (row[columns["entity details"]] or "").split("\n"):
                    key, _, value = line.partition(":")
                    key = key.strip().casefold()
                    if key == "audience users":
                        names.update(item.strip() for item in value.split(","))
                    elif key == "reset user" or (key == "name" and entity_type == "user"):
                        names.add(value.strip())
    redactor.learn_people(name for name in names if name and set(name) != {"*"})


def redact_csv(input_path: Path, output_path: Path, redactor: Redactor) -> Counter[str]:
    """Stream a CSV to a separate redacted output; never overwrite the source."""
    source = input_path.resolve()
    target = output_path.resolve()
    if source == target:
        raise ValueError("Refusing to overwrite an input file")
    if target.exists():
        raise FileExistsError(f"Output already exists: {target.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f".{target.name}.partial")
    if partial.exists():
        raise FileExistsError(f"Partial output already exists: {partial.name}")
    counts: Counter[str] = Counter()
    learn_people_from_csv(source, redactor)
    try:
        with source.open(newline="", encoding="utf-8-sig") as src, partial.open("w", newline="", encoding="utf-8") as out:
            reader = csv.DictReader(src)
            if not reader.fieldnames:
                raise ValueError(f"CSV has no header: {input_path.name}")
            writer = csv.DictWriter(out, fieldnames=reader.fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in reader:
                counts["ROWS_SCANNED"] += 1
                normalized_columns = {column.strip().casefold(): column for column in row}
                if "entity details" in normalized_columns:
                    details_column = normalized_columns["entity details"]
                    entity_type_column = normalized_columns.get("entity type")
                    entity_type = row.get(entity_type_column, "") if entity_type_column else ""
                    result = redactor.redact_event_details(row.get(details_column, "") or "", entity_type=entity_type or "")
                    row[details_column] = result.text
                    counts.update(result.counts)
                elif "license plate" in normalized_columns or "reason" in normalized_columns:
                    row, row_counts = redactor.redact_audit_row(row)
                    counts.update(row_counts)
                counts.update(redactor.pseudonymize_row(row))
                writer.writerow(row)
        partial.replace(target)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    return counts
