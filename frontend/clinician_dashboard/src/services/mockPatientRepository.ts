import type {
  AlertSeverity,
  ClinicalAlert,
  DailyCheckIn,
  ImpactDirection,
  MLRiskAssessment,
  MLRiskTier,
  MissedFollowUp,
  PatientRecord,
  PatientRepository,
  PendingInvestigation,
  RiskLevel,
} from '../types/patient';

export const DISCLAIMER_TEXT =
  'This experimental prototype developed exclusively for a hackathon demonstration. It is not clinically validated';

export const RISK_SORT_ORDER: Record<RiskLevel, number> = {
  Red: 0,
  Amber: 1,
  Green: 2,
};

interface PatientTemplate {
  patientId: string;
  riskLevel: RiskLevel;
  primaryDiagnosis: string;
  daysSinceDischarge: number;
  carePathway: string;
  dischargeSummary: string;
  vitalLabel: string;
  baseSymptom: number;
  symptomSlope: number;
  basePain: number;
  missedDays: number[];
  missedMedDays: number[];
  flaggedDays: number[];
  baseTempC: number;
  tempSpikeDays: number[];
  vitalGenerator:
    | 'weight_gain'
    | 'glucose_high'
    | 'spo2_borderline'
    | 'knee_rom'
    | 'hr_normal'
    | 'spo2_stable';
  notesByPhase: [string, string, string];
  painOverrides?: Record<number, number>;
}

const PATIENT_TEMPLATES: PatientTemplate[] = [
  {
    patientId: 'PT-101',
    riskLevel: 'Red',
    primaryDiagnosis: 'Heart Failure (NYHA Class III)',
    daysSinceDischarge: 4,
    carePathway: 'Cardiology Transitional Care',
    dischargeSummary:
      'Discharged on oral loop diuretic regimen, ACE inhibitor, and daily weight monitoring (<1.5 L fluid restriction). Escalate for >1.5 kg 48-hour weight gain or worsening orthopnea.',
    vitalLabel: 'Daily Weight',
    baseSymptom: 4,
    symptomSlope: 0.35,
    basePain: 2,
    missedDays: [4, 7, 10, 12, 13, 14],
    missedMedDays: [8, 10, 11, 12, 13, 14],
    flaggedDays: [11, 12, 13, 14],
    baseTempC: 36.7,
    tempSpikeDays: [],
    vitalGenerator: 'weight_gain',
    notesByPhase: [
      'Mild ankle swelling in evening; taking morning water pill.',
      'Skipped evening check-in; felt more winded walking to kitchen.',
      'Needed two extra pillows to sleep; shoes feel tight.',
    ],
  },
  {
    patientId: 'PT-104',
    riskLevel: 'Red',
    primaryDiagnosis: 'Diabetic Foot Infection',
    daysSinceDischarge: 6,
    carePathway: 'Wound Care & Endocrinology',
    dischargeSummary:
      'Completed IV-to-oral step-down antibiotic course for right plantar ulcer. Requires daily offloading, dressing checks, and glycemic logs.',
    vitalLabel: 'Fasting Glucose',
    baseSymptom: 4,
    symptomSlope: 0.3,
    basePain: 4,
    missedDays: [5, 8, 11, 13, 14],
    missedMedDays: [6, 9, 11, 13, 14],
    flaggedDays: [12, 13, 14],
    baseTempC: 36.9,
    tempSpikeDays: [12, 13, 14],
    vitalGenerator: 'glucose_high',
    notesByPhase: [
      'Dressing clean and dry; mild soreness when offloading.',
      'Missed afternoon antibiotic dose; wound border looks pinker.',
      'Increased warmth and drainage on gauze; felt feverish overnight.',
    ],
  },
  {
    patientId: 'PT-102',
    riskLevel: 'Amber',
    primaryDiagnosis: 'Community-Acquired Pneumonia',
    daysSinceDischarge: 8,
    carePathway: 'Pulmonary Follow-Up',
    dischargeSummary:
      'Discharged off supplemental oxygen with 7-day oral antibiotic completion and home pulse oximetry twice daily.',
    vitalLabel: 'Resting SpO2',
    baseSymptom: 5,
    symptomSlope: -0.12,
    basePain: 2,
    missedDays: [6, 9, 12],
    missedMedDays: [7, 12],
    flaggedDays: [9, 13],
    baseTempC: 37.1,
    tempSpikeDays: [3],
    vitalGenerator: 'spo2_borderline',
    notesByPhase: [
      'Productive cough in morning; resting comfortably on room air.',
      'Mild shortness of breath climbing stairs; resting SpO2 93%.',
      'Cough improving slowly; occasional chest tightness after activity.',
    ],
  },
  {
    patientId: 'PT-105',
    riskLevel: 'Amber',
    primaryDiagnosis: 'Total Knee Replacement (Right)',
    daysSinceDischarge: 10,
    carePathway: 'Orthopedic Rehab Pathway',
    dischargeSummary:
      'Post-op right TKA. Home physical therapy 3x/week, DVT prophylaxis, ice elevation, and multimodal analgesia.',
    vitalLabel: 'Knee Flexion',
    baseSymptom: 5,
    symptomSlope: -0.1,
    basePain: 5,
    missedDays: [5, 11],
    missedMedDays: [8, 11],
    flaggedDays: [10],
    baseTempC: 36.8,
    tempSpikeDays: [],
    vitalGenerator: 'knee_rom',
    notesByPhase: [
      'Incision staples intact; icing every 3 hours after home PT.',
      'Moderate stiffness after physical therapy; mild calf tightness.',
      'Swelling improved with elevation; pain 5/10 during flexion.',
    ],
    painOverrides: { 8: 4, 9: 5, 10: 7 },
  },
  {
    patientId: 'PT-103',
    riskLevel: 'Green',
    primaryDiagnosis: 'Post-Appendectomy (Laparoscopic)',
    daysSinceDischarge: 12,
    carePathway: 'General Surgery Recovery',
    dischargeSummary:
      'Uncomplicated laparoscopic appendectomy. Incision sites clean; gradual return to regular diet and light ambulation.',
    vitalLabel: 'Resting HR',
    baseSymptom: 3,
    symptomSlope: -0.2,
    basePain: 3,
    missedDays: [],
    missedMedDays: [],
    flaggedDays: [],
    baseTempC: 36.6,
    tempSpikeDays: [],
    vitalGenerator: 'hr_normal',
    notesByPhase: [
      'Port sites dry; mild abdominal soreness when standing up.',
      'Tolerating full meals; walking 15 minutes twice daily.',
      'No pain medication needed today; incisions healing well.',
    ],
  },
  {
    patientId: 'PT-106',
    riskLevel: 'Green',
    primaryDiagnosis: 'COPD Exacerbation (Post-Discharge)',
    daysSinceDischarge: 14,
    carePathway: 'Respiratory Home Monitoring',
    dischargeSummary:
      'Stabilized post-prednisone taper and inhaler optimization. Continue maintenance bronchodilators and daily symptom tracking.',
    vitalLabel: 'Resting SpO2',
    baseSymptom: 3,
    symptomSlope: -0.15,
    basePain: 1,
    missedDays: [4],
    missedMedDays: [],
    flaggedDays: [],
    baseTempC: 36.5,
    tempSpikeDays: [],
    vitalGenerator: 'spo2_stable',
    notesByPhase: [
      'Used rescue inhaler once before morning walk; breathing steady.',
      'Completed steroid taper; sleeping through the night.',
      'Breathing back to baseline; daily walks without wheezing.',
    ],
  },
];

interface ClinicalExtrasSeed {
  missedFollowUps: Array<[string, number, string]>;
  pendingInvestigations: Array<[string, number, string]>;
  mlProbability: number;
  mlTier: MLRiskTier;
  topFactors: Array<[string, ImpactDirection, number]>;
}

const MOCK_CLINICAL_EXTRAS: Record<string, ClinicalExtrasSeed> = {
  'PT-101': {
    missedFollowUps: [
      ['Cardiology Transitional Clinic', -2, 'Missed — Outreach Sent'],
      ['Telehealth Diuretic Titration Call', -1, 'Missed — Reschedule Pending'],
    ],
    pendingInvestigations: [
      ['Serum Electrolytes (BMP) & Creatinine', 1, 'Ordered — Sample Pending'],
      ['Repeat NT-proBNP Assay', 2, 'Awaiting Lab Result'],
    ],
    mlProbability: 0.84,
    mlTier: 'High',
    topFactors: [
      ['Progressive Weight Trend (+2.8 kg)', 'Increases Risk', 0.31],
      ['Missed Consecutive Diuretic Doses', 'Increases Risk', 0.24],
      ['Dyspnea / Orthopnea Severity (≥7/10)', 'Increases Risk', 0.18],
    ],
  },
  'PT-104': {
    missedFollowUps: [
      ['Podiatry Wound Care Clinic', -1, 'No-Show — Urgent Rebook'],
    ],
    pendingInvestigations: [
      ['Deep Wound Culture & Sensitivity', 1, 'Awaiting Lab Result'],
      ['Right Foot Radiograph (Osteomyelitis Screen)', 2, 'Scheduled'],
      ['HbA1c & CRP Inflammatory Panel', 1, 'Ordered — Sample Pending'],
    ],
    mlProbability: 0.79,
    mlTier: 'High',
    topFactors: [
      ['Post-Discharge Fever Spike (38.2°C)', 'Increases Risk', 0.29],
      ['Fasting Glucose Trend (>220 mg/dL)', 'Increases Risk', 0.21],
      ['Oral Antibiotic Adherence Gap', 'Increases Risk', 0.16],
    ],
  },
  'PT-102': {
    missedFollowUps: [
      ['Pulmonary Nurse Telehealth Check-In', -2, 'Missed — Reschedule Pending'],
    ],
    pendingInvestigations: [
      ['Repeat Chest X-Ray (Resolution Check)', 5, 'Scheduled'],
      ['Resting Pulse Oximetry Spot Audit', 1, 'Pending Patient Upload'],
    ],
    mlProbability: 0.54,
    mlTier: 'Medium',
    topFactors: [
      ['Borderline Resting SpO2 (92–94%)', 'Increases Risk', 0.17],
      ['Missed Follow-Up Check-In (Day 12)', 'Increases Risk', 0.12],
      ['Afebrile Course Since Day 4', 'Decreases Risk', -0.09],
    ],
  },
  'PT-105': {
    missedFollowUps: [
      ['Outpatient Physical Therapy Session #3', -3, 'Missed — Rescheduled'],
    ],
    pendingInvestigations: [
      ['Lower Extremity Venous Doppler (DVT Screen)', 1, 'Scheduled'],
    ],
    mlProbability: 0.48,
    mlTier: 'Medium',
    topFactors: [
      ['3-Day Rising Pain Trajectory (4 → 7/10)', 'Increases Risk', 0.19],
      ['Missed PT Mobility Session', 'Increases Risk', 0.11],
      ['Progressive Knee Flexion ROM (>95°)', 'Decreases Risk', -0.1],
    ],
  },
  'PT-103': {
    missedFollowUps: [],
    pendingInvestigations: [],
    mlProbability: 0.11,
    mlTier: 'Low',
    topFactors: [
      ['100% Check-In & Medication Adherence', 'Decreases Risk', -0.22],
      ['Afebrile Recovery Across 14 Days', 'Decreases Risk', -0.14],
      ['Pain Resolution to ≤1/10', 'Decreases Risk', -0.11],
    ],
  },
  'PT-106': {
    missedFollowUps: [],
    pendingInvestigations: [
      ['Outpatient Spirometry Reassessment', 7, 'Scheduled'],
    ],
    mlProbability: 0.18,
    mlTier: 'Low',
    topFactors: [
      ['Stable Resting SpO2 (95–97%)', 'Decreases Risk', -0.19],
      ['High Inhaler & Check-In Adherence', 'Decreases Risk', -0.15],
      ['Single Early Missed Check-In (Day 4)', 'Increases Risk', 0.05],
    ],
  },
};

function createSeededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (1664525 * state + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

function addDaysIso(baseDate: Date, offsetDays: number): string {
  const copy = new Date(baseDate.getTime());
  copy.setDate(copy.getDate() + offsetDays);
  return copy.toISOString().slice(0, 10);
}

function formatVitalReading(
  generator: PatientTemplate['vitalGenerator'],
  dayIdx: number,
  rand: () => number
): string {
  switch (generator) {
    case 'weight_gain': {
      const weight = 78.2 + dayIdx * 0.22 + (rand() * 0.35 - 0.15);
      return `${weight.toFixed(1)} kg`;
    }
    case 'glucose_high': {
      const glucose = Math.round(162 + dayIdx * 5.2 + (rand() * 20 - 8));
      return `${glucose} mg/dL`;
    }
    case 'spo2_borderline': {
      const spo2 = Math.max(91, Math.min(96, 94 + Math.round(rand() * 2 - 1)));
      return `${spo2}%`;
    }
    case 'knee_rom': {
      const deg = Math.min(115, 74 + dayIdx * 2 + Math.round(rand() * 5 - 2));
      return `${deg}°`;
    }
    case 'hr_normal': {
      const hr = Math.round(76 - dayIdx * 0.4 + (rand() * 6 - 3));
      return `${hr} bpm`;
    }
    case 'spo2_stable': {
      const spo2 = Math.min(98, 94 + Math.floor(dayIdx * 0.2) + (rand() > 0.5 ? 1 : 0));
      return `${spo2}%`;
    }
  }
}

export function sortPatientsByRisk(patients: PatientRecord[]): PatientRecord[] {
  return [...patients].sort((a, b) => {
    const riskDiff = RISK_SORT_ORDER[a.riskLevel] - RISK_SORT_ORDER[b.riskLevel];
    if (riskDiff !== 0) return riskDiff;
    const adherenceDiff = a.adherencePct - b.adherencePct;
    if (adherenceDiff !== 0) return adherenceDiff;
    return a.patientId.localeCompare(b.patientId);
  });
}

function clampFollowUpDays(days: number): number {
  if (!Number.isFinite(days)) return 14;
  return Math.max(1, Math.min(90, Math.round(days)));
}

function generateCheckInsForTemplate(
  tpl: PatientTemplate,
  followUpDays: number,
  seed: number,
  referenceDate = new Date()
): DailyCheckIn[] {
  const days = clampFollowUpDays(followUpDays);
  const rand = createSeededRandom(seed + tpl.patientId.charCodeAt(3) * 31);
  const checkIns: DailyCheckIn[] = [];

  for (let dayNum = 1; dayNum <= days; dayNum += 1) {
    const checkinDate = addDaysIso(referenceDate, -(days - dayNum));
    const isExtendedRedMissed =
      dayNum > 14 && tpl.riskLevel === 'Red' && dayNum % 3 === 0;
    const isExtendedAmberMissed =
      dayNum > 14 && tpl.riskLevel === 'Amber' && dayNum % 6 === 0;
    const completed =
      !tpl.missedDays.includes(dayNum) &&
      !isExtendedRedMissed &&
      !isExtendedAmberMissed;
    const medicationTaken =
      completed &&
      !tpl.missedMedDays.includes(dayNum) &&
      !(dayNum > 14 && tpl.riskLevel === 'Red' && dayNum % 2 === 0);

    const effectiveStep = Math.min(dayNum - 1, 16);
    const rawSymptom = tpl.baseSymptom + effectiveStep * tpl.symptomSlope;
    const symptomScore = completed
      ? Math.max(0, Math.min(10, Math.round(rawSymptom + (rand() * 1.2 - 0.6))))
      : 0;
    let painScore = 0;
    if (completed) {
      if (tpl.painOverrides && tpl.painOverrides[dayNum] !== undefined) {
        painScore = tpl.painOverrides[dayNum];
      } else {
        painScore = Math.max(
          0,
          Math.min(
            10,
            Math.round(
              tpl.basePain +
                effectiveStep * (tpl.symptomSlope * 0.6) +
                (rand() * 1.0 - 0.5)
            )
          )
        );
      }
    }

    const isExtendedFever =
      dayNum > 14 &&
      tpl.tempSpikeDays.length > 0 &&
      tpl.riskLevel === 'Red' &&
      dayNum % 5 === 0;

    let temperatureC: number | null = null;
    if (completed) {
      temperatureC =
        tpl.tempSpikeDays.includes(dayNum) || isExtendedFever
          ? Number((tpl.baseTempC + 1.1 + rand() * 0.5).toFixed(1))
          : Number((tpl.baseTempC + (rand() * 0.5 - 0.2)).toFixed(1));
    }

    let note = tpl.notesByPhase[2];
    if (dayNum <= 5) {
      note = tpl.notesByPhase[0];
    } else if (dayNum <= 10) {
      note = tpl.notesByPhase[1];
    }
    if (!completed) {
      note = 'No check-in submitted by patient for this day.';
    }

    const symptomCount = completed
      ? Math.max(
          symptomScore > 0 ? 1 : 0,
          Math.min(6, Math.round(symptomScore * 0.6))
        )
      : 0;

    const isFlagged =
      tpl.flaggedDays.includes(dayNum) ||
      (dayNum > 14 && tpl.riskLevel === 'Red' && (dayNum % 4 === 0 || isExtendedFever));

    checkIns.push({
      dayNumber: dayNum,
      checkinDate,
      completed,
      medicationTaken,
      symptomScore,
      symptomCount,
      painScore,
      temperatureC,
      keyVitalLabel: tpl.vitalLabel,
      keyVitalValue: completed
        ? formatVitalReading(tpl.vitalGenerator, dayNum, rand)
        : '—',
      patientNote: note,
      flagged: isFlagged,
    });
  }

  return checkIns;
}

function computeAdherencePct(checkIns: DailyCheckIn[]): number {
  if (checkIns.length === 0) return 100;
  const completedCount = checkIns.filter((c) => c.completed).length;
  const medCount = checkIns.filter((c) => c.medicationTaken).length;
  return Math.round(((completedCount + medCount) / (checkIns.length * 2)) * 100);
}

export function buildSimulatedPatients(
  seed = 42,
  referenceDate = new Date(),
  followUpDays = 14
): PatientRecord[] {
  const days = clampFollowUpDays(followUpDays);

  const patients: PatientRecord[] = PATIENT_TEMPLATES.map((tpl) => {
    const dischargeDate = addDaysIso(referenceDate, -tpl.daysSinceDischarge);
    const checkIns = generateCheckInsForTemplate(tpl, days, seed, referenceDate);
    const adherencePct = computeAdherencePct(checkIns);

    const extras = MOCK_CLINICAL_EXTRAS[tpl.patientId];
    const missedFollowUps: MissedFollowUp[] = (extras?.missedFollowUps ?? []).map(
      ([visitType, offsetDays, status]) => ({
        visitType,
        scheduledDate: addDaysIso(referenceDate, offsetDays),
        status,
      })
    );
    const pendingInvestigations: PendingInvestigation[] = (
      extras?.pendingInvestigations ?? []
    ).map(([testName, offsetDays, status]) => ({
      testName,
      expectedDate: addDaysIso(referenceDate, offsetDays),
      status,
    }));
    const mlRisk: MLRiskAssessment = {
      riskProbability: extras?.mlProbability ?? 0.25,
      riskTier: extras?.mlTier ?? 'Low',
      modelNote:
        'Supportive risk indicator only — not a medical diagnosis. Placeholder explanation values shown; structured for SHAP/model replacement.',
      topFactors: (extras?.topFactors ?? []).slice(0, 3).map(
        ([featureName, impactDirection, shapPlaceholder]) => ({
          featureName,
          impactDirection,
          shapPlaceholder,
        })
      ),
    };

    return {
      patientId: tpl.patientId,
      riskLevel: tpl.riskLevel,
      primaryDiagnosis: tpl.primaryDiagnosis,
      dischargeDate,
      daysSinceDischarge: tpl.daysSinceDischarge,
      followUpDays: days,
      adherencePct,
      carePathway: tpl.carePathway,
      dischargeSummary: tpl.dischargeSummary,
      checkIns,
      missedFollowUps,
      pendingInvestigations,
      mlRisk,
    };
  });

  return sortPatientsByRisk(patients);
}

export class InMemoryMockPatientRepository implements PatientRepository {
  private seed: number;
  private defaultFollowUpDays: number;
  private patients: PatientRecord[];

  constructor(initialSeed = 42, defaultFollowUpDays = 14) {
    this.seed = initialSeed;
    this.defaultFollowUpDays = clampFollowUpDays(defaultFollowUpDays);
    this.patients = buildSimulatedPatients(
      this.seed,
      new Date(),
      this.defaultFollowUpDays
    );
  }

  loadPatients(refresh = false, followUpDays?: number): PatientRecord[] {
    if (followUpDays !== undefined) {
      this.defaultFollowUpDays = clampFollowUpDays(followUpDays);
    }
    if (refresh) {
      this.seed += 1;
      this.patients = buildSimulatedPatients(
        this.seed,
        new Date(),
        this.defaultFollowUpDays
      );
    }
    return sortPatientsByRisk(this.patients);
  }

  getPatient(patientId: string): PatientRecord | undefined {
    return this.patients.find((p) => p.patientId === patientId);
  }

  addPatient(patient: PatientRecord): PatientRecord[] {
    const normalized: PatientRecord = {
      ...patient,
      followUpDays: clampFollowUpDays(patient.followUpDays),
    };
    const idx = this.patients.findIndex(
      (p) => p.patientId.toLowerCase() === normalized.patientId.toLowerCase()
    );
    if (idx >= 0) {
      this.patients[idx] = normalized;
    } else {
      this.patients = [...this.patients, normalized];
    }
    return sortPatientsByRisk(this.patients);
  }

  addPendingInvestigation(
    patientId: string,
    investigation: PendingInvestigation
  ): PatientRecord[] {
    this.patients = this.patients.map((p) =>
      p.patientId === patientId
        ? {
            ...p,
            pendingInvestigations: [...p.pendingInvestigations, investigation],
          }
        : p
    );
    return sortPatientsByRisk(this.patients);
  }

  addMissedFollowUp(
    patientId: string,
    followUp: MissedFollowUp
  ): PatientRecord[] {
    this.patients = this.patients.map((p) =>
      p.patientId === patientId
        ? {
            ...p,
            missedFollowUps: [...p.missedFollowUps, followUp],
          }
        : p
    );
    return sortPatientsByRisk(this.patients);
  }

  private applyFollowUpDaysToPatient(
    patient: PatientRecord,
    days: number
  ): PatientRecord {
    const clamped = clampFollowUpDays(days);
    const tpl = PATIENT_TEMPLATES.find((t) => t.patientId === patient.patientId);
    if (tpl) {
      const regenerated = generateCheckInsForTemplate(
        tpl,
        clamped,
        this.seed,
        new Date()
      );
      return {
        ...patient,
        followUpDays: clamped,
        checkIns: regenerated,
        adherencePct: computeAdherencePct(regenerated),
      };
    }
    return {
      ...patient,
      followUpDays: clamped,
    };
  }

  updateFollowUpDays(patientId: string, followUpDays: number): PatientRecord[] {
    const clamped = clampFollowUpDays(followUpDays);
    this.patients = this.patients.map((p) =>
      p.patientId === patientId ? this.applyFollowUpDaysToPatient(p, clamped) : p
    );
    return sortPatientsByRisk(this.patients);
  }

  updateAllFollowUpDays(followUpDays: number): PatientRecord[] {
    const clamped = clampFollowUpDays(followUpDays);
    this.defaultFollowUpDays = clamped;
    this.patients = this.patients.map((p) =>
      this.applyFollowUpDaysToPatient(p, clamped)
    );
    return sortPatientsByRisk(this.patients);
  }
}

export function deriveActiveAlerts(patients: PatientRecord[]): ClinicalAlert[] {
  const alerts: ClinicalAlert[] = [];

  for (const patient of sortPatientsByRisk(patients)) {
    if (patient.riskLevel !== 'Red' && patient.riskLevel !== 'Amber') {
      continue;
    }
    const severity: AlertSeverity = patient.riskLevel;
    const checkIns = patient.checkIns;

    // 1. Severe symptom escalation (e.g., severe breathlessness)
    const severeDays = checkIns.filter((c) => c.completed && c.symptomScore >= 7);
    if (severeDays.length > 0) {
      const latest = severeDays[severeDays.length - 1];
      const reason = patient.primaryDiagnosis.includes('Heart Failure')
        ? 'Severe breathlessness reported with progressive weight trend'
        : `Severe symptom escalation reported (${latest.symptomScore}/10)`;
      alerts.push({
        alertId: `${patient.patientId}-SYMPTOM-D${latest.dayNumber}`,
        patientId: patient.patientId,
        riskLevel: severity,
        reason,
        dayNumber: latest.dayNumber,
        timestamp: `${latest.checkinDate} 08:45`,
      });
    }

    // 2. Fever spike (>= 38.0 C)
    const feverDays = checkIns.filter(
      (c) => c.completed && c.temperatureC !== null && c.temperatureC >= 38.0
    );
    if (feverDays.length > 0) {
      const latestFever = feverDays[feverDays.length - 1];
      const feverReason = patient.primaryDiagnosis.includes('Diabetic Foot')
        ? `Fever spike (${latestFever.temperatureC!.toFixed(1)}°C) with increased wound drainage and elevated glucose`
        : `Fever spike (${latestFever.temperatureC!.toFixed(1)}°C) reported during post-discharge check-in`;
      alerts.push({
        alertId: `${patient.patientId}-FEVER-D${latestFever.dayNumber}`,
        patientId: patient.patientId,
        riskLevel: severity,
        reason: feverReason,
        dayNumber: latestFever.dayNumber,
        timestamp: `${latestFever.checkinDate} 09:15`,
      });
    }

    // 3. Pain increasing 3 days in a row
    const completedList = checkIns.filter((c) => c.completed);
    for (let idx = 2; idx < completedList.length; idx += 1) {
      const c1 = completedList[idx - 2];
      const c2 = completedList[idx - 1];
      const c3 = completedList[idx];
      if (
        c3.dayNumber - c2.dayNumber === 1 &&
        c2.dayNumber - c1.dayNumber === 1 &&
        c1.painScore < c2.painScore &&
        c2.painScore < c3.painScore
      ) {
        alerts.push({
          alertId: `${patient.patientId}-PAIN3D-D${c3.dayNumber}`,
          patientId: patient.patientId,
          riskLevel: severity,
          reason: `Pain increasing 3 days in a row (${c1.painScore} → ${c2.painScore} → ${c3.painScore}/10)`,
          dayNumber: c3.dayNumber,
          timestamp: `${c3.checkinDate} 14:20`,
        });
        break;
      }
    }

    // 4. Consecutive missed check-ins / missed follow-up
    let streak: DailyCheckIn[] = [];
    let bestStreak: DailyCheckIn[] = [];
    for (const c of checkIns) {
      if (!c.completed) {
        streak.push(c);
        if (streak.length >= bestStreak.length) {
          bestStreak = [...streak];
        }
      } else {
        streak = [];
      }
    }

    if (bestStreak.length >= 2) {
      const lastMissed = bestStreak[bestStreak.length - 1];
      alerts.push({
        alertId: `${patient.patientId}-MISSED-D${lastMissed.dayNumber}`,
        patientId: patient.patientId,
        riskLevel: severity,
        reason: `Missed ${bestStreak.length} consecutive check-ins and medication logs (Days ${bestStreak[0].dayNumber}–${lastMissed.dayNumber})`,
        dayNumber: lastMissed.dayNumber,
        timestamp: `${lastMissed.checkinDate} 10:00`,
      });
    } else if (patient.riskLevel === 'Amber') {
      const missed = checkIns.filter((c) => !c.completed);
      const flaggedCompleted = checkIns.filter((c) => c.completed && c.flagged);
      if (missed.length > 0 && flaggedCompleted.length > 0) {
        const lastMissed = missed[missed.length - 1];
        const followupReason = patient.primaryDiagnosis.includes('Pneumonia')
          ? 'Missed follow-up appointment check-in amid borderline oxygen saturation'
          : 'Missed scheduled post-discharge follow-up check-in';
        alerts.push({
          alertId: `${patient.patientId}-FOLLOWUP-D${lastMissed.dayNumber}`,
          patientId: patient.patientId,
          riskLevel: severity,
          reason: followupReason,
          dayNumber: lastMissed.dayNumber,
          timestamp: `${lastMissed.checkinDate} 11:30`,
        });
      }
    }
  }

  return alerts.sort((a, b) => {
    const riskDiff = RISK_SORT_ORDER[a.riskLevel] - RISK_SORT_ORDER[b.riskLevel];
    if (riskDiff !== 0) return riskDiff;
    const dayDiff = b.dayNumber - a.dayNumber;
    if (dayDiff !== 0) return dayDiff;
    return a.patientId.localeCompare(b.patientId);
  });
}
