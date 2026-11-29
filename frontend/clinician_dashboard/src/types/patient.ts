export type RiskLevel = 'Red' | 'Amber' | 'Green';

export interface DailyCheckIn {
  dayNumber: number;
  checkinDate: string; // ISO YYYY-MM-DD
  completed: boolean;
  medicationTaken: boolean;
  symptomScore: number; // 0-10
  symptomCount: number; // 0-6
  painScore: number; // 0-10
  temperatureC: number | null;
  keyVitalLabel: string;
  keyVitalValue: string;
  patientNote: string;
  flagged: boolean;
}

export interface MissedFollowUp {
  visitType: string;
  scheduledDate: string;
  status: string;
}

export interface PendingInvestigation {
  testName: string;
  expectedDate: string;
  status: string;
}

export type ImpactDirection = 'Increases Risk' | 'Decreases Risk';
export type MLRiskTier = 'High' | 'Medium' | 'Low';

export interface RiskFactorContribution {
  featureName: string;
  impactDirection: ImpactDirection;
  shapPlaceholder: number;
}

export interface MLRiskAssessment {
  riskProbability: number;
  riskTier: MLRiskTier;
  modelNote: string;
  topFactors: RiskFactorContribution[];
}

export interface PatientRecord {
  patientId: string;
  riskLevel: RiskLevel;
  primaryDiagnosis: string;
  dischargeDate: string; // ISO YYYY-MM-DD
  daysSinceDischarge: number;
  followUpDays: number;
  adherencePct: number;
  carePathway: string;
  dischargeSummary: string;
  checkIns: DailyCheckIn[];
  missedFollowUps: MissedFollowUp[];
  pendingInvestigations: PendingInvestigation[];
  mlRisk: MLRiskAssessment;
}

export type AlertSeverity = 'Red' | 'Amber';

export interface ClinicalAlert {
  alertId: string;
  patientId: string;
  riskLevel: AlertSeverity;
  reason: string;
  dayNumber: number;
  timestamp: string;
}

export interface PatientRepository {
  loadPatients(refresh?: boolean): PatientRecord[];
  getPatient(patientId: string): PatientRecord | undefined;
  addPatient(patient: PatientRecord): PatientRecord[];
  addPendingInvestigation(
    patientId: string,
    investigation: PendingInvestigation
  ): PatientRecord[];
  addMissedFollowUp(
    patientId: string,
    followUp: MissedFollowUp
  ): PatientRecord[];
  updateFollowUpDays(patientId: string, followUpDays: number): PatientRecord[];
  updateAllFollowUpDays(followUpDays: number): PatientRecord[];
}
