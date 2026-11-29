"""Rule-based discharge-summary extractor for the PostCare Companion prototype.

This is a demonstration parser, not a clinically validated system.
Every extracted item must be checked by a qualified clinician.
"""
import re
from datetime import datetime
from typing import Any


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" \t\r\n.:;,-")


def _section(text: str, labels: str) -> str | None:
    pattern = rf"(?:{labels})\s*[:\-]\s*(.+?)(?=\n|(?:\s+(?:Diagnosis|Primary diagnosis|Discharge date|Admission date|Medication|Medications|Follow[- ]?up|Restriction|Restrictions|Procedure)\s*[:\-])|$)"
    match = re.search(pattern, text, flags=re.I)
    return _clean(match.group(1)) if match else None


def _date(text: str) -> str | None:
    patterns = [
        r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\b",
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        r"\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I)
        if match:
            raw = match.group(1)
            for fmt in ("%d %B %Y", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y", "%B %d, %Y", "%B %d %Y"):
                try:
                    return datetime.strptime(raw, fmt).date().isoformat()
                except ValueError:
                    pass
            return raw
    return None


def extract_patient_admission_general(source_text: str) -> dict[str, Any]:
    patient_id_match = re.search(
        r"Patient ID\s*:?\s*([A-Z0-9-]+)",
        source_text,
        re.I
    )

    age_match = re.search(
        r"Age\s*:?\s*(\d+)\s*years?",
        source_text,
        re.I
    )

    sex_match = re.search(
        r"Sex\s*:?\s*(Male|Female|Other)",
        source_text,
        re.I
    )

    diagnosis = _section(source_text, r"(?:primary\s+)?diagnosis")
    procedure = _section(source_text, r"procedure")

    discharge_match = re.search(
        r"Discharge date\s*:?\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})",
        source_text,
        re.I
    )

    admission_match = re.search(
        r"Admission date\s*:?\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})",
        source_text,
        re.I
    )

    return {
        "patient": {
            "patient_id": patient_id_match.group(1) if patient_id_match else None,
            "age_group": age_match.group(1) if age_match else None,
            "sex": sex_match.group(1) if sex_match else None,
            "language": None
        },
        "admission": {
            "primary_diagnosis": diagnosis,
            "procedure": procedure,
            "admission_date": _date(admission_match.group(1)) if admission_match else None,
            "discharge_date": _date(discharge_match.group(1)) if discharge_match else None
        }
    }


def extract_medications_general(source_text: str) -> list[dict[str, Any]]:
    results = []
    # Handles labelled medication lines and common unlabelled instructions.
    candidates = re.findall(
        r"(?:Medication(?:s)?\s*[:\-]\s*)?([A-Z][A-Za-z][A-Za-z0-9\- ]{1,45}?)\s+(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|mL|units?))\s+(?:(orally|oral|by mouth|topical|intravenously|IV|subcutaneously)\s+)?(once daily|twice daily|three times daily|four times daily|daily|every\s+\d+\s+hours?|at night|nightly|OD|BD|TDS|QID)\s+(?:for\s+(\d+\s+(?:days?|weeks?|months?)))",
        source_text,
        flags=re.I,
    )
    for name, dose, route, frequency, duration in candidates:
        name = _clean(name)
        name = re.sub(r"^(?:take|give|start|medication)\s+", "", name, flags=re.I)
        freq = _clean(frequency).lower()
        times = {
            "once daily": 1, "daily": 1, "od": 1, "nightly": 1, "at night": 1,
            "twice daily": 2, "bd": 2, "three times daily": 3, "tds": 3,
            "four times daily": 4, "qid": 4,
        }.get(freq)
        results.append({
            "name": name, "dose": _clean(dose),
            "route": (route or "").lower().replace("by mouth", "oral") or None,
            "frequency": _clean(frequency), "times_per_day": times,
            "timing": None, "duration": _clean(duration),
            "special_instructions": None,
            "source_text_span": next(
            (s.strip() for s in re.split(r"(?<=[.!?])\s+", source_text)
            if re.search(re.escape(name), s, re.I)),
            None
            ),
        })
    return results


def extract_follow_ups_general(source_text: str) -> list[dict[str, Any]]:
    results = []
    for match in re.finditer(
        r"(?:follow[- ]?up|review|see)\s*[:\-]?\s*(?:with\s+)?(?:the\s+)?([A-Za-z ]{2,50}?)\s+(?:after|in)\s+(\d+\s+(?:days?|weeks?|months?))",
        source_text, flags=re.I
    ):
        results.append({
            "type": "clinical follow-up",
            "target_date": None,
            "interval": _clean(match.group(2)),
            "department": _clean(match.group(1)),
            "source_text_span": _clean(match.group(0)),
        })
    return results


def extract_investigations_general(source_text: str, discharge_date: str | None = None) -> list[dict[str, Any]]:
    return []


def extract_rehabilitation_general(source_text: str) -> list[dict[str, Any]]:
    return []


def extract_restrictions_general(source_text: str) -> list[dict[str, Any]]:
    results = []
    for match in re.finditer(
        r"(?:restriction|restrictions)\s*[:\-]\s*(.+?)(?=\n|$)|"
        r"(avoid\s+[^.\n]+|do\s+not\s+[^.\n]+|no\s+heavy\s+lifting[^.\n]*)",
        source_text, flags=re.I
    ):
        phrase = _clean(match.group(1) or match.group(2))
        results.append({
            "type": "activity restriction",
            "instruction": phrase,
            "source_text_span": _clean(match.group(0)),
        })
    return results


def extract_red_flags_general(source_text: str) -> list[dict[str, Any]]:
    text = re.sub(r"\s+", " ", source_text)

    warning_phrases = [
        "difficulty breathing",
        "shortness of breath",
        "breathlessness",
        "chest pain",
        "confusion",
        "fainting",
        "loss of consciousness",
        "severe bleeding",
        "persistent vomiting",
        "worsening symptoms",
        "high fever",
    ]

    results = []

    for phrase in warning_phrases:
        match = re.search(re.escape(phrase), text, re.I)

        if match:
            results.append({
                "symptom": match.group(0),
                "urgency_level": "requires_clinician_review",
                "action": "Verify warning signs and escalation advice with a clinician.",
                "source_text_span": match.group(0),
            })

    return results

def extract_discharge_summary_general(source_text: str) -> dict[str, Any]:
    source_text = source_text or ""
    patient_admission = extract_patient_admission_general(source_text)
    discharge_date = patient_admission["admission"]["discharge_date"]
    return {
        "summary_id": None,
        "patient": patient_admission["patient"],
        "admission": patient_admission["admission"],
        "medications": extract_medications_general(source_text),
        "follow_ups": extract_follow_ups_general(source_text),
        "pending_investigations": extract_investigations_general(source_text, discharge_date),
        "rehab": extract_rehabilitation_general(source_text),
        "restrictions": extract_restrictions_general(source_text),
        "red_flags": extract_red_flags_general(source_text),
        "human_review": {
            "required": True,
            "reasons": [
                "Automated rule-based extraction; clinician verification is required.",
                "Confirm all medication names, doses, routes, frequencies and durations.",
                "Confirm dates, follow-up instructions, restrictions and warning signs.",
            ],
        },
    }


def extract_plan(source_text: str) -> dict[str, Any]:
    return extract_discharge_summary_general(source_text)
