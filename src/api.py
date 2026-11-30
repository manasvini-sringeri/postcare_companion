import io
from src.app import db
from src.extraction.discharge_extractor import extract_discharge_summary_general
from datetime import date, timedelta
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader

app = FastAPI(title="Post-discharge risk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- sample data (replace with your engine later) ----------
def _checkins(days, symptom_start, symptom_step):
    out = []
    for d in range(1, days + 1):
        out.append({
            "dayNumber": d,
            "checkinDate": (date.today() - timedelta(days=days - d)).isoformat(),
            "completed": True,
            "medicationTaken": True,
            "symptomScore": round(min(10, max(0, symptom_start + symptom_step * d))),
            "symptomCount": 2,
            "painScore": 3,
            "temperatureC": 36.8,
            "keyVitalLabel": "Resting SpO2",
            "keyVitalValue": "95%",
            "patientNote": "Sample note",
            "flagged": False,
        })
    return out


def run_engine_all() -> list[dict[str, Any]]:
    def patient(pid, level, tier, prob, diag, slope):
        return {
            "patientId": pid,
            "riskLevel": level,
            "primaryDiagnosis": diag,
            "dischargeDate": (date.today() - timedelta(days=10)).isoformat(),
            "daysSinceDischarge": 10,
            "followUpDays": 10,
            "adherencePct": 90,
            "carePathway": "Sample Pathway",
            "dischargeSummary": "Sample summary.",
            "checkIns": _checkins(10, 3, slope),
            "missedFollowUps": [],
            "pendingInvestigations": [],
            "mlRisk": {
                "riskProbability": prob,
                "riskTier": tier,
                "modelNote": "Sample",
                "topFactors": [],
            },
        }

    return [
        patient("PT-201", "Red", "High", 0.82, "Pneumonia", 0.6),
        patient("PT-202", "Amber", "Medium", 0.5, "Heart Failure", 0.3),
        patient("PT-203", "Green", "Low", 0.1, "Appendectomy", -0.1),
    ]


def run_engine_alerts() -> list[dict[str, Any]]:
    return [{
        "alertId": "PT-201-SYMPTOM-D10",
        "patientId": "PT-201",
        "riskLevel": "Red",
        "reason": "Severe symptom escalation reported (8/10)",
        "dayNumber": 10,
        "timestamp": f"{date.today().isoformat()} 08:45",
    }]
# ------------------------------------------------------------------

_added: dict[str, dict] = {}


@app.get("/")
def root():
    return {"service": "Post-discharge risk API", "docs": "/docs"}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/patients")
def get_patients():
    patients = {p["patientId"]: p for p in run_engine_all()}
    patients.update(_added)
    order = {"Red": 0, "Amber": 1, "Green": 2}
    return sorted(patients.values(), key=lambda p: order[p["riskLevel"]])


@app.get("/api/alerts")
def get_alerts():
    return run_engine_alerts()


@app.post("/api/patients")
def add_patient(patient: dict):
    if "patientId" not in patient:
        raise HTTPException(400, "patientId required")
    _added[patient["patientId"]] = patient
    return get_patients()


class Investigation(BaseModel):
    testName: str
    expectedDate: str
    status: str


@app.post("/api/patients/{patient_id}/investigations")
def add_investigation(patient_id: str, inv: Investigation):
    for p in get_patients():
        if p["patientId"] == patient_id:
            _added[patient_id] = {
                **p,
                "pendingInvestigations": [*p["pendingInvestigations"], inv.model_dump()],
            }
            return get_patients()
    raise HTTPException(404, "patient not found")



@app.post("/api/discharge-summary/extract")
async def extract_discharge_summary(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file")

    data = await file.read()

    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join(
            (page.extract_text() or "") for page in reader.pages
        ).strip()
    except Exception:
        raise HTTPException(400, "Could not read this PDF")

    if not text:
        raise HTTPException(
            422, "No text found (scanned PDFs need OCR)"
        )

    try:
        extracted_data = extract_discharge_summary_general(text)
    except Exception as err:
        raise HTTPException(
            422, f"Discharge extraction failed: {str(err)}"
        )

    return {
        "text": text,
        "extraction": extracted_data
    }

@app.get("/api/db/patients")
def get_db_patients():
    return db.list_patient_overview()


@app.get("/api/patients/{patient_id}/checkins")
def get_patient_checkins(patient_id: str):
    checkins = db.get_checkins(patient_id)

    if not checkins:
        raise HTTPException(404, "No check-ins found")

    return checkins
