
"""Convert discharge extraction output into the backend recovery-plan format.

This is a mapping layer, not a clinical decision-maker.
Ambiguous or missing information is flagged for human review.
"""

import re


def _number(value):
    """Extract a positive number from values such as 5 or '5 days'."""
    if value is None or isinstance(value, bool):
        return None

    match = re.search(r"\d+(?:\.\d+)?", str(value))

    if not match:
        return None

    number = float(match.group())

    return int(number) if number.is_integer() and number > 0 else None


def _text(value):
    """Return non-empty text, otherwise None."""
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _follow_up_type(value):
    """Map extracted follow-up wording to the backend's allowed categories."""
    value = (_text(value) or "").lower()

    if "wound" in value:
        return "wound_check"
    if "suture" or "stitch" in value:
        if "suture" in value or "stitch" in value:
            return "suture_removal"
    if "lab" in value or "blood test" in value:
        return "lab_test"
    if "scan" in value or "imaging" in value or "x-ray" in value:
        return "imaging"
    if "clinic" in value or "doctor" in value or "review" in value:
        return "clinic_visit"

    return "other"


def _restriction_category(value):
    """Map restriction wording to the backend's allowed categories."""
    value = (_text(value) or "").lower()

    if "diet" in value or "food" in value:
        return "diet"
    if "driv" in value:
        return "driving"
    if "bath" in value or "shower" in value:
        return "bathing"
    if "wound" in value or "dressing" in value:
        return "wound_care"
    if "activ" in value or "exercise" in value or "lift" in value:
        return "activity"

    return "other"


def _urgency(value, review_notes, index):
    """Map explicit urgency. Flag missing or unclear urgency for review."""
    value = (_text(value) or "").lower()

    if "emergency" in value:
        return "emergency"
    if "call_doctor" in value or "call doctor" in value:
        return "call_doctor"

    review_notes.append(
        f"Red flag {index + 1}: urgency is unclear. "
        "The provisional call_doctor value must be reviewed by a clinician."
    )
    return "call_doctor"


def extraction_to_plan(extraction, patient_id=None):
    """Convert one extraction JSON object into a backend recovery plan.

    Returns:
        (plan, review_notes)

    The caller must validate the plan and obtain human approval
    before activating it.
    """
    review_notes = []

    patient = extraction.get("patient") or {}
    admission = extraction.get("admission") or {}

    resolved_patient_id = (
        _text(patient_id)
        or _text(patient.get("patient_id"))
    )

    if not resolved_patient_id:
        resolved_patient_id = "REVIEW_REQUIRED"
        review_notes.append("Patient ID is missing. Enter and verify it.")

    diagnosis = _text(admission.get("primary_diagnosis"))
    if not diagnosis:
        diagnosis = "REVIEW REQUIRED"
        review_notes.append("Primary diagnosis is missing.")

    discharge_date = _text(admission.get("discharge_date"))
    if not discharge_date:
        review_notes.append("Discharge date is missing.")

    plan = {
        "patient": {
            "patient_id": resolved_patient_id,
            "age_group": _text(patient.get("age_group")),
            "sex": _text(patient.get("sex")),
        },
        "admission": {
            "primary_diagnosis": diagnosis,
            "procedure": _text(admission.get("procedure")),
            "admission_date": _text(admission.get("admission_date")),
            "discharge_date": discharge_date,
        },
        "medications": [],
        "follow_ups": [],
        "pending_investigations": [],
        "rehab": [],
        "restrictions": [],
        "red_flags": [],
    }

    # MEDICATIONS
    for index, item in enumerate(extraction.get("medications") or []):
        name = _text(item.get("name"))
        frequency = _number(item.get("times_per_day"))
        duration = _number(item.get("duration"))

        needs_review = False

        if not name:
            review_notes.append(f"Medication {index + 1}: name is missing.")
            continue

        if frequency is None:
            needs_review = True
            review_notes.append(
                f"{name}: frequency needs human review."
            )

        if duration is None:
            needs_review = True
            review_notes.append(
                f"{name}: duration is unclear. Confirm whether it is ongoing."
            )

        plan["medications"].append({
            "name": name,
            "dose": _text(item.get("dose")),
            "route": _text(item.get("route")),
            "frequency_per_day": frequency,
            "as_needed": False,
            "timing": _text(item.get("timing")),
            "duration_days": duration,
            "ongoing": duration is None,
            "instructions": _text(item.get("special_instructions")),
            "source_sentence": _text(item.get("source_text_span")),
            "needs_review": needs_review,
        })

    # FOLLOW-UPS
    for index, item in enumerate(extraction.get("follow_ups") or []):
        description = (
            _text(item.get("type"))
            or _text(item.get("department"))
            or "Follow-up appointment"
        )

        interval = _text(item.get("interval"))
        after_days = _number(interval)

        target_date = _text(item.get("target_date"))

        needs_review = False
        if not target_date and after_days is None:
            needs_review = True
            review_notes.append(
                f"Follow-up {index + 1}: date or interval needs review."
            )

        plan["follow_ups"].append({
            "type": _follow_up_type(item.get("type")),
            "description": description,
            "department": _text(item.get("department")),
            "date": target_date,
            "after_days": after_days,
            "source_sentence": _text(item.get("source_text_span")),
            "needs_review": needs_review,
        })

    # PENDING INVESTIGATIONS
    for index, item in enumerate(
        extraction.get("pending_investigations") or []
    ):
        test = _text(item.get("test_name"))

        if not test:
            review_notes.append(
                f"Investigation {index + 1}: test name is missing."
            )
            continue

        plan["pending_investigations"].append({
            "test": test,
            "expected_date": _text(item.get("expected_date")),
            "after_days": None,
            "source_sentence": _text(item.get("source_text_span")),
            "needs_review": not bool(_text(item.get("expected_date"))),
        })

    # REHABILITATION
    for index, item in enumerate(extraction.get("rehab") or []):
        activity = _text(item.get("activity"))

        if not activity:
            review_notes.append(
                f"Rehabilitation item {index + 1}: activity is missing."
            )
            continue

        frequency = _number(item.get("frequency"))
        if frequency is None:
            review_notes.append(
                f"{activity}: frequency needs human review."
            )

        plan["rehab"].append({
            "activity": activity,
            "frequency_per_day": frequency,
            "duration_minutes": _number(item.get("duration")),
            "instructions": _text(item.get("progression_note")),
            "source_sentence": _text(item.get("source_text_span")),
            "needs_review": frequency is None,
        })

    # RESTRICTIONS
    for item in extraction.get("restrictions") or []:
        instruction = _text(item.get("instruction"))
        if not instruction:
            continue

        plan["restrictions"].append({
            "category": _restriction_category(item.get("type")),
            "text": instruction,
            "source_sentence": _text(item.get("source_text_span")),
        })

    # RED FLAGS
    for index, item in enumerate(extraction.get("red_flags") or []):
        symptom = _text(item.get("symptom"))

        if not symptom:
            review_notes.append(
                f"Red flag {index + 1}: symptom description is missing."
            )
            continue

        plan["red_flags"].append({
            "sign": symptom,
            "urgency": _urgency(
                item.get("urgency_level"), review_notes, index
            ),
            "action": _text(item.get("action")),
            "source_sentence": _text(item.get("source_text_span")),
        })

    if not discharge_date:
        review_notes.append(
            "The plan cannot pass backend validation until "
            "the discharge date is supplied."
        )

    return plan, review_notes
