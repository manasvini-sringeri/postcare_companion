
"""Main Streamlit application for PostCare Companion."""

import json
import sys
from datetime import datetime, date
from pathlib import Path

import streamlit as st

# Resolve project folders
ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "src" / "app"
EXTRACTION_DIR = ROOT / "src" / "extraction"
PLAN_DIR = ROOT / "src" / "plan"

for folder in (APP_DIR, EXTRACTION_DIR, PLAN_DIR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import db
import reminders
from adapter import extraction_to_plan
from validate import validate_plan


# ---------- Application setup ----------

st.set_page_config(
    page_title="PostCare Companion",
    page_icon="🏥",
    layout="wide",
)

db.init_db()

st.title("🏥 PostCare Companion")
st.caption("Post-discharge recovery coordination and monitoring")

st.warning(
    "Demonstration application only. Extracted information and recovery "
    "plans must be checked and approved by an authorised clinician. "
    "This application does not provide medical advice or emergency care."
)


# ---------- Sidebar navigation ----------

page = st.sidebar.radio(
    "Navigation",
    [
        "Upload discharge data",
        "Patient recovery",
        "Clinician dashboard",
    ],
)


# ---------- 1. Upload discharge data ----------

if page == "Upload discharge data":

    st.header("Upload discharge extraction")

    st.write(
        "Upload a JSON file produced by your discharge-summary "
        "extraction pipeline."
    )

    uploaded_file = st.file_uploader(
        "Choose extraction JSON",
        type=["json"],
    )

    if uploaded_file is not None:

        try:
            extraction = json.load(uploaded_file)

            st.success("JSON file uploaded successfully.")

            with st.expander("View original extraction data"):
                st.json(extraction)

            if st.button("Convert to recovery plan"):

                plan, review_notes = extraction_to_plan(extraction)

                st.session_state["draft_plan"] = plan
                st.session_state["review_notes"] = review_notes

        except (json.JSONDecodeError, TypeError, ValueError) as error:
            st.error(f"Unable to read the JSON file: {error}")

    # Display generated plan
    if "draft_plan" in st.session_state:

        st.divider()
        st.subheader("Recovery plan review")

        review_notes = st.session_state.get("review_notes", [])

        if review_notes:
            st.warning("The following items require attention:")
            for note in review_notes:
                st.write(f"- {note}")
        else:
            st.info("No additional review notes were generated.")

        plan_text = st.text_area(
            "Review and edit the recovery plan JSON",
            value=json.dumps(
                st.session_state["draft_plan"],
                indent=2,
            ),
            height=450,
            key="plan_editor",
        )

        try:
            edited_plan = json.loads(plan_text)
            errors = validate_plan(edited_plan)

            if errors:
                st.error("The recovery plan does not pass validation.")
                for error in errors:
                    st.write(f"- {error}")
            else:
                st.success("The recovery plan passes schema validation.")

                st.warning(
                    "Schema validation checks structure and required fields. "
                    "It does not establish clinical correctness."
                )

                clinician_approved = st.checkbox(
                    "I confirm that an authorised clinician has reviewed "
                    "and approved this plan."
                )

                if st.button(
                    "Activate recovery plan",
                    disabled=not clinician_approved,
                ):
                    try:
                        plan_id, event_count = reminders.activate_plan(
                            edited_plan
                        )

                        st.success(
                            f"Plan activated. Plan ID: {plan_id}. "
                            f"{event_count} reminder events generated."
                        )

                        del st.session_state["draft_plan"]
                        st.session_state.pop("review_notes", None)
                        st.session_state.pop("plan_editor", None)

                    except Exception as error:
                        st.error(f"Could not activate the plan: {error}")

        except json.JSONDecodeError:
            st.error("Please correct the JSON syntax before proceeding.")


# ---------- 2. Patient recovery ----------

elif page == "Patient recovery":

    st.header("Patient recovery")

    patients = db.list_patients()

    if not patients:
        st.info("No patients have been registered yet.")
    else:

        patient_ids = [p["patient_id"] for p in patients]

        patient_id = st.selectbox(
            "Select patient",
            patient_ids,
        )

        if patient_id:

            plan_row = db.get_latest_plan(patient_id)

            if plan_row:
                st.subheader("Latest recovery plan")

                plan = plan_row["plan"]

                st.write(
                    "**Diagnosis:**",
                    plan["admission"]["primary_diagnosis"],
                )

                st.write(
                    "**Discharge date:**",
                    plan["admission"]["discharge_date"],
                )

            else:
                st.info("No recovery plan is available for this patient.")

            st.divider()
            st.subheader("Upcoming reminders")

            now = datetime.now()

            due_events = reminders.get_due_now(
                patient_id,
                now,
            )

            if due_events:
                for event in due_events:

                    st.write(
                        f"**{event['title']}** — "
                        f"{event['due_time']} "
                        f"({event['type']})"
                    )

                    if st.button(
                        "Mark as completed",
                        key=f"done_{event['event_id']}",
                    ):
                        reminders.mark_done(event["event_id"])
                        st.rerun()
            else:
                st.info("No reminders are currently due.")

            st.divider()
            st.subheader("All recovery tasks")

            all_events = db.get_events(patient_id)

            if all_events:
                st.dataframe(
                    [
                        {
                            "Task": e["title"],
                            "Type": e["type"],
                            "Due": e["due_time"],
                            "Status": e["status"],
                        }
                        for e in all_events
                    ],
                    use_container_width=True,
                )
            else:
                st.info("No recovery tasks have been generated.")

            st.divider()
            st.subheader("Daily check-in")

            with st.form("daily_checkin"):

                pain = st.slider(
                    "Pain level (0 = no pain, 10 = worst pain)",
                    min_value=0,
                    max_value=10,
                    value=0,
                )

                wellbeing = st.selectbox(
                    "How are you feeling today?",
                    [
                        "Good",
                        "Fair",
                        "Not well",
                    ],
                )

                difficulties = st.text_area(
                    "Any difficulties or concerns?",
                )

                submitted = st.form_submit_button(
                    "Submit check-in"
                )

                if submitted:

                    answers = {
                        "pain": pain,
                        "wellbeing": wellbeing,
                        "difficulties": difficulties,
                    }

                    db.save_checkin(
                        patient_id,
                        date.today().isoformat(),
                        answers,
                    )

                    st.success("Daily check-in recorded.")


# ---------- 3. Clinician dashboard ----------

elif page == "Clinician dashboard":

    st.header("Clinician dashboard")

    patients = db.list_patients()
    alerts = db.get_alerts(only_open=True)

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Registered patients", len(patients))

    with col2:
        st.metric("Unacknowledged alerts", len(alerts))

    st.divider()

    st.subheader("Registered patients")

    if patients:
        patient_rows = []

        for patient in patients:

            latest_plan = db.get_latest_plan(
                patient["patient_id"]
            )

            patient_rows.append({
                "Patient ID": patient["patient_id"],
                "Age group": patient.get("age_group"),
                "Sex": patient.get("sex"),
                "Diagnosis": (
                    latest_plan["diagnosis"]
                    if latest_plan else "No plan"
                ),
                "Discharge date": (
                    latest_plan["discharge_date"]
                    if latest_plan else None
                ),
            })

        st.dataframe(
            patient_rows,
            use_container_width=True,
        )
    else:
        st.info("No patients registered.")

    st.divider()
    st.subheader("Open alerts")

    if alerts:

        for alert in alerts:

            st.write(
                f"**{alert['level'].upper()}** — "
                f"{alert['patient_id']}: {alert['reason']}"
            )

            if st.button(
                "Acknowledge alert",
                key=f"alert_{alert['alert_id']}",
            ):
                db.acknowledge_alert(alert["alert_id"])
                st.rerun()

    else:
        st.success("There are no open alerts.")

    st.divider()
    st.subheader("Latest risk assessments")

    risk_scores = db.list_latest_risks()

    if risk_scores:

        st.dataframe(
            [
                {
                    "Patient ID": r["patient_id"],
                    "Rule level": r["rule_level"],
                    "ML level": r["ml_level"],
                    "Final level": r["final_level"],
                    "Assessment time": r["created_time"],
                }
                for r in risk_scores
            ],
            use_container_width=True,
        )

    else:
        st.info(
            "No risk assessments have been recorded yet. "
            "Risk assessment integration is a later development step."
        )


# ---------- Footer ----------

st.divider()

st.caption(
    "PostCare Companion | Prototype for post-discharge care coordination"
)
