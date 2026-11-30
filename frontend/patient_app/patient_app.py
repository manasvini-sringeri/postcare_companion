"""PostCare Companion - patient app (Streamlit).

Run from the repo root:  python -m streamlit run frontend/patient_app/patient_app.py
"""
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st

from discharge_extractor import extract_plan
from adapter import extraction_to_plan

ROOT = Path(__file__).resolve().parents[2]       # repo root (contains src/, docs/, data/, frontend/)
sys.path.insert(0, str(ROOT))                    # enables: from src.risk.engine import RiskEngine
for sub in ("src/app", "src/plan", "src/extraction"):
    sys.path.insert(0, str(ROOT / sub))          # enables: import db, import reminders, validate, extract
sys.path.insert(0, str(ROOT / "src" / "extraction"))

import db                                        # noqa: E402
import reminders                                 # noqa: E402
from validate import validate_plan               # noqa: E402
from src.risk.engine import RiskEngine           # noqa: E402

from src.extraction.discharge_extractor import extract_plan
from src.extraction.adapter import extraction_to_plan

DISCLAIMER = ("Research prototype. Not clinically validated and not medical advice. "
              "In an emergency, contact emergency services.")
DATE_FMT = "%Y-%m-%d"

# ---- risk engine settings ----
RISK_DB = ROOT / "postcare_risk.db"                         # separate file so it cannot clash with postcare.db tables
RULES_CSV = ROOT / "docs" / "safety_rules.csv"
MODEL_PATH = ROOT / "models" / "readmission_model.joblib"   # EDIT: your trained pipeline (optional; rules work without it)
TREAT_ALL_MEDICINES_AS_CRITICAL = True                      # R11 needs 'critical' medicines; set False to disable it
DEFAULT_MESSAGE = {"red": "Contact your doctor or emergency services now.",
                   "amber": "Please call your clinic today.",
                   "green": "No concerns from today's check-in. Keep following your plan."}

# plan red-flag wording -> check-in symptom key
SYMPTOM_WORDS = {
    "feeling_feverish": ("fever", "chill", "temperature"),
    "breathlessness": ("breath",),
    "chest_pain": ("chest",),
    "bleeding": ("bleed", "blood"),
    "fainting": ("faint", "collapse", "blackout"),
    "wound_discharge": ("discharge", "pus", "ooz", "leak"),
    "wound_redness": ("redness", "reddening", "red wound", "red skin", "inflam"),
    "calf_swelling": ("calf", "leg swelling", "leg pain"),
    "vomiting": ("vomit", "throwing up"),
    "swelling": ("swell",),
}

SECTIONS = [
    ("Medicines", "medications", ["name", "dose", "frequency_per_day", "timing", "duration_days"]),
    ("Appointments and tests", "follow_ups", ["description", "date", "after_days"]),
    ("Pending investigations", "pending_investigations", ["test", "expected_date", "after_days"]),
    ("Rehabilitation", "rehab", ["activity", "frequency_per_day", "instructions"]),
    ("Warning signs", "red_flags", ["sign", "urgency", "action"]),
]
TYPE_LABELS = [("medicine", "Medicines"), ("rehab", "Rehabilitation exercises"),
               ("follow_up", "Appointments and reminders"), ("checkin", "Daily check-in")]

st.set_page_config(page_title="PostCare Companion", layout="wide")
db.init_db()
if "sim_time" not in st.session_state:
    st.session_state.sim_time = datetime.now().replace(second=0, microsecond=0)
if "history" not in st.session_state:
    st.session_state.history = {}


def sim_now():
    return st.session_state.sim_time


def current_patient():
    return st.session_state.get("patient_id")


# ---------------------------------------------------------------- risk engine adapter
def load_plan(patient):
    """Latest confirmed plan as a dict (handles a row with a json_plan column or a plain dict)."""
    row = db.get_latest_plan(patient)
    if not row:
        return {}
    try:
        row = dict(row)
    except (TypeError, ValueError):
        return {}
    if "json_plan" in row:
        plan = row["json_plan"]
        return json.loads(plan) if isinstance(plan, str) else (plan or {})
    return row


def plan_for_engine(plan):
    """Map free-text red flags ('sign') onto check-in symptom keys; emergency beats call-doctor."""
    flags = {}
    for f in plan.get("red_flags") or []:
        sign = str(f.get("sign") or f.get("symptom") or "").lower()
        urgency_text = str(f.get("urgency") or "").lower()
        urgency = "emergency" if any(w in urgency_text for w in ("emerg", "urgent", "immediate")) else "call_doctor"
        for key, words in SYMPTOM_WORDS.items():
            if any(w in sign for w in words) and flags.get(key) != "emergency":
                flags[key] = urgency
    return {**plan, "red_flags": [{"symptom": k, "urgency": u} for k, u in flags.items()]}


def profile_tags(plan):
    """Condition tags used by rules with a condition scope (surgical, wound, heart_failure ...)."""
    adm = plan.get("admission") or {}
    text = f"{adm.get('primary_diagnosis') or ''} {adm.get('procedure') or ''}".lower()
    tags = set()
    if "heart" in text or "cardiac" in text:
        tags.add("heart_failure")
    if any(w in text for w in ("pneumonia", "copd")):
        tags.add("pneumonia")
    if "diabet" in text:
        tags.add("diabetic_foot")
    if any(w in text for w in ("knee", "hip", "replacement", "arthroplasty", "fracture")):
        tags.add("orthopaedic")
    if any(w in text for w in ("appendic", "ectomy", "otomy", "plasty", "surgery", "replacement", "repair")) \
            or adm.get("procedure"):
        tags.add("surgical")
    if tags & {"surgical", "orthopaedic", "diabetic_foot"}:
        tags.add("wound")
    return tuple(sorted(tags))


def engine_events(patient):
    out = []
    for e in db.get_events(patient):
        e = dict(e)
        kind = "medication" if e["type"] == "medicine" else e["type"]
        out.append({"type": kind, "status": e["status"], "due_time": e["due_time"], "title": e.get("title"),
                    "critical": bool(e.get("critical", TREAT_ALL_MEDICINES_AS_CRITICAL)) if kind == "medication" else False})
    return out


def load_model():
    if MODEL_PATH.exists():
        try:
            import joblib
            return joblib.load(MODEL_PATH)
        except Exception:
            return None
    return None


def _run_engine(model, patient, day, kwargs):
    engine = RiskEngine(str(RISK_DB), str(RULES_CSV), model=model)
    try:
        return engine.assess(patient, day, **kwargs), engine.by_id
    finally:
        engine.db.close()


def assess_patient(patient, now):
    """Run the safety rules + ML score for this patient and return what the screen needs."""
    reminders.mark_missed(patient, now)
    plan = plan_for_engine(load_plan(patient))
    hist = st.session_state.history.get(patient, {"checkins": {}, "vitals": {}})
    kwargs = dict(plan=plan, checkins=list(hist["checkins"].values()), vitals=list(hist["vitals"].values()),
                  events=engine_events(patient), profile=profile_tags(plan))
    day = now.strftime(DATE_FMT)
    model = load_model()
    try:
        res, by_id = _run_engine(model, patient, day, kwargs)
    except Exception:
        if model is None:
            raise
        res, by_id = _run_engine(None, patient, day, kwargs)   # model failed: fall back to rules only

    level = res["final_level"]
    messages = [by_id[f["rule_id"]]["patient_message"] for f in res["fired"]
                if f["level"] == level and by_id[f["rule_id"]]["patient_message"]]
    reasons = [re.sub(r"\s*\[[^\]]*\]", "", f["reason"]) for f in res["fired"]
               if by_id[f["rule_id"]]["category"] != "ml"]
    if res["explanation"]["ml_only"]:
        reasons.append("Your recovery risk indicator is above average. It only helps prioritise follow-up "
                       "and is not a diagnosis.")
    return {"final_level": level, "message": messages[0] if messages else DEFAULT_MESSAGE[level],
            "reasons": reasons}


# ---------------------------------------------------------------- sidebar
def sidebar():
    st.sidebar.title("PostCare Companion")
    st.sidebar.info(DISCLAIMER)

    patients = [p["patient_id"] for p in db.list_patient_overview() if p["diagnosis"]]
    if patients:
        current = current_patient()
        index = patients.index(current) if current in patients else 0
        st.session_state.patient_id = st.sidebar.selectbox("Patient", patients, index=index)

    st.sidebar.subheader("Simulated time")
    st.sidebar.write(sim_now().strftime("%a %d %b %Y, %H:%M"))
    c1, c2 = st.sidebar.columns(2)
    if c1.button("+1 hour"):
        st.session_state.sim_time += timedelta(hours=1)
        st.rerun()
    if c2.button("+1 day"):
        st.session_state.sim_time += timedelta(days=1)
        st.rerun()
    if st.sidebar.button("Jump to next task") and current_patient():
        now_text = sim_now().strftime(db.TIME_FORMAT)
        later = [e for e in db.get_events(current_patient(), status="pending")
                 if e["due_time"] > now_text]
        if later:
            st.session_state.sim_time = datetime.strptime(later[0]["due_time"], db.TIME_FORMAT)
            st.rerun()
    if st.sidebar.button("Set to current time"):
        st.session_state.sim_time = datetime.now().replace(second=0, microsecond=0)
        st.rerun()

    return st.sidebar.radio("Page", ["Load summary", "Today's tasks", "Daily check-in"])


# ---------------------------------------------------------------- page 1
def show_draft(plan):
    st.subheader("Check your plan")
    admission = plan.get("admission") or {}
    st.write(f"**Diagnosis:** {admission.get('primary_diagnosis')}  |  "
             f"**Discharge date:** {admission.get('discharge_date')}")
    for title, key, columns in SECTIONS:
        rows = plan.get(key) or []
        if rows:
            st.markdown(f"**{title}**")
            st.dataframe(
                [{**{c: r.get(c) for c in columns},
                  "please check": "Yes" if r.get("needs_review") else ""} for r in rows],
                hide_index=True)
    for item in plan.get("restrictions") or []:
        st.write(f"- {item.get('text')}")

    patient_id = st.text_input(
        "Anonymous patient ID (do not use a real name)",
        value=(plan.get("patient") or {}).get("patient_id") or "P100")
    if st.button("Confirm plan and start reminders", type="primary"):
        patient_id = patient_id.strip()
        plan["patient"] = {**(plan.get("patient") or {}), "patient_id": patient_id}
        errors = validate_plan(plan)
        if errors:
            st.error("The plan has problems that must be fixed first:")
            for message in errors:
                st.write("-", message)
        elif db.get_latest_plan(patient_id):
            st.error(f"{patient_id} already has a plan. Please use a new patient ID.")
        else:
            _, count = reminders.activate_plan(plan)
            st.session_state.patient_id = patient_id
            st.session_state.sim_time = datetime.strptime(
                plan["admission"]["discharge_date"], DATE_FMT).replace(hour=7, minute=30)
            st.session_state.pop("draft", None)
            st.success(f"Plan saved with {count} reminders. Open 'Today's tasks' in the sidebar.")


def page_load():
    st.header("1. Load your discharge summary")
    st.caption("Paste the discharge summary. You will check the plan before it starts.")
    text = st.text_area("Discharge summary", height=250)
    c1, c2 = st.columns(2)
    if c1.button("Extract plan", type="primary"):
        if not text.strip():
            st.error("Please paste a discharge summary first.")
        elif extract_plan is None:
            st.error("The extractor is not connected yet. Edit the import near the top of "
                     "this file, or use the sample plan.")
        else:
            try:
                extraction = extract_plan(text)
                plan, review_notes = extraction_to_plan(extraction)
                st.session_state.draft = plan
                st.session_state.extraction_review_notes = review_notes
            except Exception as err:
                st.error(f"Could not read this summary: {err}")
    if c2.button("Use sample plan (demo)"):
        with open(ROOT / "data" / "sample_plan.json", encoding="utf-8") as f:
            st.session_state.draft = json.load(f)
    if st.session_state.get("draft"):
        show_draft(st.session_state.draft)
        review_notes = st.session_state.get("extraction_review_notes", [])
        if review_notes:
            st.warning("Some extracted information needs verification:")
            for note in review_notes:
                st.write("- ", note)


# ---------------------------------------------------------------- page 2
def task_status(event, now):
    if event["status"] == "done":
        return "Done"
    if event["status"] == "missed":
        return "Missed"
    due = datetime.strptime(event["due_time"], db.TIME_FORMAT)
    return "Due now" if due <= now + timedelta(minutes=reminders.DUE_WINDOW_MINUTES) else "Later"


def page_tasks():
    patient = current_patient()
    if not patient:
        st.info("Load and confirm a plan first (page 'Load summary').")
        return
    now = sim_now()
    reminders.mark_missed(patient, now)
    st.header("Today's tasks")
    st.caption(f"Simulated time: {now:%A %d %B %Y, %H:%M}")

    due = reminders.get_due_now(patient, now)
    if due:
        st.warning(f"{len(due)} task(s) due now")

    adherence = reminders.adherence(patient, now)
    columns = st.columns(4)
    for column, (key, label) in zip(columns, [("medicine", "Medicines"), ("rehab", "Rehab"),
                                              ("follow_up", "Appointments"), ("overall", "Overall")]):
        a = adherence[key]
        column.metric(label, f"{a['percent']}%" if a["percent"] is not None else "-")
        column.caption(f"{a['done']} of {a['due']} done in the last 7 days")

    day = now.strftime(DATE_FMT)
    events = db.get_events(patient, start=f"{day} 00:00:00", end=f"{day} 23:59:59")
    if not events:
        st.info("No tasks today.")
    for type_key, label in TYPE_LABELS:
        todays = [e for e in events if e["type"] == type_key]
        if not todays:
            continue
        st.subheader(label)
        for e in todays:
            status = task_status(e, now)
            c1, c2, c3, c4 = st.columns([1, 5, 2, 2])
            c1.write(e["due_time"][11:16])
            c2.write(e["title"])
            c3.write(f"**{status}**")
            if status != "Done":
                if c4.button("Mark done", key=f"done_{e['event_id']}", disabled=(status == "Later")):
                    reminders.mark_done(e["event_id"], now)
                    st.rerun()


# ---------------------------------------------------------------- page 3
def show_result(result):
    level = result["final_level"]
    {"red": st.error, "amber": st.warning, "green": st.success}[level](result["message"])
    if level == "red":
        st.error("If you feel very unwell, contact emergency services now.")
    if result["reasons"]:
        with st.expander("Why am I seeing this?"):
            for reason in result["reasons"]:
                st.write("-", reason)


def page_checkin():
    patient = current_patient()
    if not patient:
        st.info("Load and confirm a plan first (page 'Load summary').")
        return
    now = sim_now()
    st.header("Daily check-in")
    st.caption(f"Date: {now:%A %d %B %Y}")

    guide = ROOT / "docs" / "measurement_instructions.md"
    if guide.exists():
        with st.expander("How to take these readings"):
            st.markdown(guide.read_text(encoding="utf-8"))

    with st.form("checkin_form"):
        pain = st.slider("Pain level (0 = none, 10 = worst)", 0, 10, 0)
        temp = st.number_input("Temperature in degrees C (leave at 0 if not measured)",
                               min_value=0.0, max_value=43.0, value=0.0, step=0.1)
        st.markdown("**Do you have any of these?**")
        c1, c2 = st.columns(2)
        feverish = c1.checkbox("Feeling feverish or having chills")
        breathless = c1.selectbox("Breathlessness", ["none", "mild", "severe"])
        chest_pain = c1.checkbox("Chest pain")
        bleeding = c1.selectbox("Bleeding", ["none", "minor", "heavy"])
        fainting = c2.checkbox("Fainting, or feeling about to faint")
        discharge = c2.checkbox("Discharge or oozing from the wound")
        redness = c2.checkbox("Redness around the wound")
        calf = c2.checkbox("Calf pain or swelling")
        vomiting = c2.checkbox("Vomiting")
        swelling = c2.checkbox("New swelling")
        with st.expander("Optional: other readings (leave at 0 if not measured)"):
            v1, v2, v3 = st.columns(3)
            heart_rate = v1.number_input("Heart rate (beats per minute)", 0, 250, 0)
            spo2 = v2.number_input("Oxygen saturation (%)", 0, 100, 0)
            resp_rate = v3.number_input("Breathing rate (per minute)", 0, 60, 0)
            systolic = v1.number_input("Blood pressure, upper number", 0, 300, 0)
            diastolic = v2.number_input("Blood pressure, lower number", 0, 200, 0)
            weight = v3.number_input("Weight (kg)", 0.0, 300.0, 0.0, step=0.1)
        submitted = st.form_submit_button("Submit check-in", type="primary")

    if not submitted:
        return
    answers = {"pain_score": pain, "symptoms": {
        "feeling_feverish": feverish, "breathlessness": breathless, "chest_pain": chest_pain,
        "bleeding": bleeding, "fainting": fainting, "wound_discharge": discharge,
        "wound_redness": redness, "calf_swelling": calf, "vomiting": vomiting,
        "swelling": swelling}}
    if temp > 0:
        answers["temperature"] = round(temp, 1)
    day = now.strftime(DATE_FMT)
    db.save_checkin(patient, day, answers)

    readings = {"temp_c": temp, "heart_rate": heart_rate, "spo2": spo2, "systolic": systolic,
                "diastolic": diastolic, "resp_rate": resp_rate, "weight_kg": weight}
    readings = {k: v for k, v in readings.items() if v}
    if readings:
        db.save_vitals(patient, now.strftime(db.TIME_FORMAT), source="manual", **readings)
    for e in db.get_events(patient, start=f"{day} 00:00:00", end=f"{day} 23:59:59"):
        if e["type"] == "checkin" and e["status"] != "done":
            reminders.mark_done(e["event_id"], now)

    # keep history for the trend and missed-reading rules (one entry per day)
    hist = st.session_state.history.setdefault(patient, {"checkins": {}, "vitals": {}})
    hist["checkins"][day] = {"date": day, "pain_score": pain, "temperature": answers.get("temperature"),
                             "symptoms": answers["symptoms"]}
    if readings:
        hist["vitals"][day] = {"date": day, **readings}

    try:
        result = assess_patient(patient, now)
    except Exception as err:
        st.error(f"Your check-in was saved, but the safety rules could not be applied: {err}")
        return
    st.success("Check-in saved.")
    show_result(result)


# ---------------------------------------------------------------- start
def main():
    page = sidebar()
    {"Load summary": page_load, "Today's tasks": page_tasks, "Daily check-in": page_checkin}[page]()
    st.divider()
    st.caption(DISCLAIMER)


if __name__ == "__main__":
    main()