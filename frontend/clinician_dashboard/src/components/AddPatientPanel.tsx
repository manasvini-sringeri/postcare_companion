import { useMemo, useState, type FormEvent } from 'react';
import { Plus, Trash2, UserPlus, X } from 'lucide-react';
import { api } from '../services/api';
import type {
  DailyCheckIn,
  MissedFollowUp,
  PatientRecord,
  PendingInvestigation,
  RiskLevel,
} from '../types/patient';

interface AddPatientPanelProps {
  existingIds: string[];
  onAddPatient: (patient: PatientRecord) => void;
  onCancel: () => void;
}

interface PendingInvestigationDraft {
  id: number;
  testName: string;
  expectedDate: string;
  status: string;
}

interface FollowUpDraft {
  id: number;
  visitType: string;
  scheduledDate: string;
  status: string;
}

function getNextSuggestedPatientId(existingIds: string[]): string {
  let maxNum = 106;
  for (const id of existingIds) {
    const match = /^PT-(\d+)$/i.exec(id.trim());
    if (match) {
      const parsed = Number.parseInt(match[1], 10);
      if (!Number.isNaN(parsed) && parsed > maxNum) {
        maxNum = parsed;
      }
    }
  }
  return `PT-${maxNum + 1}`;
}

function getTodayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function computeDaysSinceDischarge(dischargeIso: string): number {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const discharge = new Date(`${dischargeIso}T00:00:00`);
  if (Number.isNaN(discharge.getTime())) return 0;
  const diffDays = Math.round((today.getTime() - discharge.getTime()) / 86400000);
  return Math.max(0, diffDays);
}

export function AddPatientPanel({
  existingIds,
  onAddPatient,
  onCancel,
}: AddPatientPanelProps) {
  const suggestedId = useMemo(
    () => getNextSuggestedPatientId(existingIds),
    [existingIds]
  );

  const [patientId, setPatientId] = useState(suggestedId);
  const [riskLevel, setRiskLevel] = useState<RiskLevel>('Amber');
  const [primaryDiagnosis, setPrimaryDiagnosis] = useState('');
  const [carePathway, setCarePathway] = useState('Transitional Care Follow-Up');
  const [dischargeDate, setDischargeDate] = useState(getTodayIso);
  const [followUpDays, setFollowUpDays] = useState(14);
  const [adherencePct, setAdherencePct] = useState(100);
  const [dischargeSummary, setDischargeSummary] = useState('');
    const [pdfError, setPdfError] = useState<string | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);

  const handlePdfUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setPdfError(null);
    setPdfLoading(true);
    try {
      setDischargeSummary(await api.extractDischargeSummary(file));
    } catch (err) {
      setPdfError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setPdfLoading(false);
      e.target.value = ''; // allow re-uploading the same file
    }
  };

  // Optional initial post-discharge check-in
  const [includeInitialCheckIn, setIncludeInitialCheckIn] = useState(true);
  const [painScore, setPainScore] = useState(2);
  const [temperatureC, setTemperatureC] = useState('36.8');
  const [symptomCount, setSymptomCount] = useState(1);
  const [symptomScore, setSymptomScore] = useState(2);
  const [keyVitalLabel, setKeyVitalLabel] = useState('Resting SpO2');
  const [keyVitalValue, setKeyVitalValue] = useState('97%');
  const [medicationTaken, setMedicationTaken] = useState(true);
  const [flagged, setFlagged] = useState(false);
  const [patientNote, setPatientNote] = useState(
    'Initial post-discharge intake completed; instructions reviewed.'
  );

  // Dynamic lists for pending investigations and follow-up entries
  const [nextDraftId, setNextDraftId] = useState(3);
  const [pendingInvestigations, setPendingInvestigations] = useState<
    PendingInvestigationDraft[]
  >(() => [
    {
      id: 1,
      testName: '',
      expectedDate: getTodayIso(),
      status: 'Ordered — Sample Pending',
    },
  ]);

  const [followUpEntries, setFollowUpEntries] = useState<FollowUpDraft[]>(() => [
    {
      id: 2,
      visitType: '',
      scheduledDate: getTodayIso(),
      status: 'Scheduled Follow-Up',
    },
  ]);

  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleAddInvestigationRow = () => {
    const id = nextDraftId;
    setNextDraftId((prev) => prev + 1);
    setPendingInvestigations((prev) => [
      ...prev,
      {
        id,
        testName: '',
        expectedDate: getTodayIso(),
        status: 'Ordered — Sample Pending',
      },
    ]);
  };

  const handleUpdateInvestigationRow = (
    id: number,
    field: keyof Omit<PendingInvestigationDraft, 'id'>,
    value: string
  ) => {
    setPendingInvestigations((prev) =>
      prev.map((row) => (row.id === id ? { ...row, [field]: value } : row))
    );
  };

  const handleRemoveInvestigationRow = (id: number) => {
    setPendingInvestigations((prev) => prev.filter((row) => row.id !== id));
  };

  const handleAddFollowUpRow = () => {
    const id = nextDraftId;
    setNextDraftId((prev) => prev + 1);
    setFollowUpEntries((prev) => [
      ...prev,
      {
        id,
        visitType: '',
        scheduledDate: getTodayIso(),
        status: 'Scheduled Follow-Up',
      },
    ]);
  };

  const handleUpdateFollowUpRow = (
    id: number,
    field: keyof Omit<FollowUpDraft, 'id'>,
    value: string
  ) => {
    setFollowUpEntries((prev) =>
      prev.map((row) => (row.id === id ? { ...row, [field]: value } : row))
    );
  };

  const handleRemoveFollowUpRow = (id: number) => {
    setFollowUpEntries((prev) => prev.filter((row) => row.id !== id));
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const cleanId = patientId.trim().toUpperCase();
    const cleanDiagnosis = primaryDiagnosis.trim();

    if (!cleanId) {
      setErrorMessage('Please enter an anonymous Patient ID (e.g., PT-107).');
      return;
    }

    if (existingIds.some((id) => id.toLowerCase() === cleanId.toLowerCase())) {
      setErrorMessage(
        `Patient ID "${cleanId}" already exists in the cohort. Enter a unique ID.`
      );
      return;
    }

    if (!cleanDiagnosis) {
      setErrorMessage('Please enter the Primary Diagnosis at discharge.');
      return;
    }

    const cleanDate = dischargeDate || getTodayIso();
    const daysSinceDischarge = computeDaysSinceDischarge(cleanDate);
    const parsedAdherence = Math.max(0, Math.min(100, Math.round(adherencePct || 0)));

    const checkIns: DailyCheckIn[] = [];
    if (includeInitialCheckIn) {
      const parsedTemp = Number.parseFloat(temperatureC);
      const validTemp = Number.isNaN(parsedTemp)
        ? 36.8
        : Number(Math.max(34.0, Math.min(42.5, parsedTemp)).toFixed(1));
      const clampedPain = Math.max(0, Math.min(10, Math.round(painScore)));
      const clampedSymptomCount = Math.max(0, Math.min(6, Math.round(symptomCount)));
      const clampedSymptomScore = Math.max(0, Math.min(10, Math.round(symptomScore)));

      checkIns.push({
        dayNumber: 1,
        checkinDate: getTodayIso(),
        completed: true,
        medicationTaken,
        symptomScore: clampedSymptomScore,
        symptomCount: clampedSymptomCount,
        painScore: clampedPain,
        temperatureC: validTemp,
        keyVitalLabel: keyVitalLabel.trim() || 'Key Vital',
        keyVitalValue: keyVitalValue.trim() || 'Nominal',
        patientNote:
          patientNote.trim() || 'Initial post-discharge check-in logged by clinician.',
        flagged: flagged || validTemp >= 38.0 || clampedSymptomScore >= 7,
      });
    }

    const savedInvestigations: PendingInvestigation[] = pendingInvestigations
      .filter((row) => row.testName.trim().length > 0)
      .map((row) => ({
        testName: row.testName.trim(),
        expectedDate: row.expectedDate || getTodayIso(),
        status: row.status.trim() || 'Ordered',
      }));

    const savedFollowUps: MissedFollowUp[] = followUpEntries
      .filter((row) => row.visitType.trim().length > 0)
      .map((row) => ({
        visitType: row.visitType.trim(),
        scheduledDate: row.scheduledDate || getTodayIso(),
        status: row.status.trim() || 'Follow-Up Logged',
      }));

    const mlProbability =
      riskLevel === 'Red' ? 0.78 : riskLevel === 'Amber' ? 0.45 : 0.14;
    const mlTier =
      riskLevel === 'Red' ? 'High' : riskLevel === 'Amber' ? 'Medium' : 'Low';

    const newPatient: PatientRecord = {
      patientId: cleanId,
      riskLevel,
      primaryDiagnosis: cleanDiagnosis,
      dischargeDate: cleanDate,
      daysSinceDischarge,
      followUpDays: Math.max(1, Math.min(90, Math.round(followUpDays || 14))),
      adherencePct: parsedAdherence,
      carePathway: carePathway.trim() || 'General Transitional Care',
      dischargeSummary:
        dischargeSummary.trim() ||
        `Post-discharge monitoring initiated for ${cleanDiagnosis}. Follow transitional care instructions and report worsening symptoms.`,
      checkIns,
      missedFollowUps: savedFollowUps,
      pendingInvestigations: savedInvestigations,
      mlRisk: {
        riskProbability: mlProbability,
        riskTier: mlTier,
        modelNote:
          'Supportive risk indicator only — not a medical diagnosis. Placeholder explanation values shown; structured for SHAP/model replacement.',
        topFactors: [
          {
            featureName: `Initial Discharge Risk Tier (${mlTier})`,
            impactDirection:
              riskLevel === 'Green' ? 'Decreases Risk' : 'Increases Risk',
            shapPlaceholder: riskLevel === 'Green' ? -0.15 : 0.22,
          },
        ],
      },
    };

    onAddPatient(newPatient);
  };

  return (
    <section
      aria-labelledby="add-patient-heading"
      className="rounded-lg border border-slate-200 bg-white overflow-hidden"
    >
      <div className="flex items-center justify-between gap-4 border-b border-slate-200 bg-slate-50/70 px-5 py-3">
        <div className="flex items-center gap-2">
          <UserPlus className="h-4 w-4 text-slate-700" aria-hidden="true" />
          <h2
            id="add-patient-heading"
            className="text-sm font-semibold text-slate-900"
          >
            Add Patient Information After Discharge
          </h2>
        </div>

        <button
          type="button"
          onClick={onCancel}
          aria-label="Close add patient form"
          className="rounded-md p-1 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 transition-colors cursor-pointer"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <form onSubmit={handleSubmit} className="p-5 space-y-5">
        {errorMessage && (
          <div
            role="alert"
            className="rounded-md border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-800"
          >
            {errorMessage}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div>
            <label
              htmlFor="add-patient-id"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Anonymous Patient ID *
            </label>
            <input
              id="add-patient-id"
              type="text"
              value={patientId}
              onChange={(e) => {
                setPatientId(e.target.value);
                setErrorMessage(null);
              }}
              placeholder="PT-107"
              required
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 font-mono-tabular text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="add-patient-risk"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Discharge Risk Level *
            </label>
            <select
              id="add-patient-risk"
              value={riskLevel}
              onChange={(e) => setRiskLevel(e.target.value as RiskLevel)}
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none cursor-pointer"
            >
              <option value="Red">High Risk</option>
              <option value="Amber">Moderate Risk</option>
              <option value="Green">Low Risk</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="add-patient-discharge-date"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Discharge Date *
            </label>
            <input
              id="add-patient-discharge-date"
              type="date"
              value={dischargeDate}
              onChange={(e) => setDischargeDate(e.target.value)}
              required
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 font-mono-tabular text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="add-patient-followup-days"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Follow-Up Days Required *
            </label>
            <div className="flex items-center gap-1.5">
              <input
                id="add-patient-followup-days"
                type="number"
                min={1}
                max={90}
                value={followUpDays}
                onChange={(e) => setFollowUpDays(Number(e.target.value))}
                required
                className="w-16 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
              <div className="flex items-center gap-1">
                {[7, 14, 21, 30].map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setFollowUpDays(preset)}
                    className={`rounded border px-1.5 py-1 font-mono-tabular text-[11px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                      followUpDays === preset
                        ? 'border-slate-900 bg-slate-900 text-white'
                        : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    {preset}d
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div>
            <label
              htmlFor="add-patient-adherence"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Baseline Adherence %
            </label>
            <input
              id="add-patient-adherence"
              type="number"
              min={0}
              max={100}
              value={adherencePct}
              onChange={(e) => setAdherencePct(Number(e.target.value))}
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 font-mono-tabular text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="add-patient-diagnosis"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Primary Diagnosis *
            </label>
            <input
              id="add-patient-diagnosis"
              type="text"
              value={primaryDiagnosis}
              onChange={(e) => {
                setPrimaryDiagnosis(e.target.value);
                setErrorMessage(null);
              }}
              placeholder="e.g., Post-CABG Recovery, Acute Cholecystitis, Heart Failure"
              required
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="add-patient-pathway"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Care Pathway
            </label>
            <input
              id="add-patient-pathway"
              type="text"
              value={carePathway}
              onChange={(e) => setCarePathway(e.target.value)}
              placeholder="e.g., Cardiology Transitional Care"
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
            />
          </div>
        </div>

               <div>
          <label
            htmlFor="add-patient-summary"
            className="block text-xs font-medium text-slate-700 mb-1"
          >
            Post-Discharge Summary &amp; Escalation Plan
          </label>
          <textarea
            id="add-patient-summary"
            rows={6}
            value={dischargeSummary}
            onChange={(e) => setDischargeSummary(e.target.value)}
            placeholder="Key discharge medications, monitoring targets, and red-flag escalation thresholds..."
            className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
          />

          
          <div className="mt-2 flex items-center gap-3">
            <label className="inline-flex cursor-pointer items-center rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100">
              {pdfLoading ? 'Reading PDF...' : 'Upload Discharge PDF'}
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={handlePdfUpload}
                disabled={pdfLoading}
                className="sr-only"
              />
            </label>
            {pdfLoading && (
              <span className="text-xs text-slate-500">Extracting text...</span>
            )}
          </div>
        </div>

        <div className="border-t border-slate-200 pt-4 space-y-3">
          <div className="flex items-center justify-between">
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={includeInitialCheckIn}
                onChange={(e) => setIncludeInitialCheckIn(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-900"
              />
              Include Initial Post-Discharge Check-In (Day 1 Vitals &amp; Tracking)
            </label>
          </div>

          {includeInitialCheckIn && (
            <div className="rounded-md border border-slate-200 bg-slate-50/70 p-4 space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                <div>
                  <label
                    htmlFor="add-pain-score"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Pain (0–10)
                  </label>
                  <input
                    id="add-pain-score"
                    type="number"
                    min={0}
                    max={10}
                    value={painScore}
                    onChange={(e) => setPainScore(Number(e.target.value))}
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="add-temp-c"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Temp (°C)
                  </label>
                  <input
                    id="add-temp-c"
                    type="number"
                    step="0.1"
                    min={34}
                    max={42.5}
                    value={temperatureC}
                    onChange={(e) => setTemperatureC(e.target.value)}
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="add-symptom-count"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Symptoms (0–6)
                  </label>
                  <input
                    id="add-symptom-count"
                    type="number"
                    min={0}
                    max={6}
                    value={symptomCount}
                    onChange={(e) => setSymptomCount(Number(e.target.value))}
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="add-symptom-score"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Severity (0–10)
                  </label>
                  <input
                    id="add-symptom-score"
                    type="number"
                    min={0}
                    max={10}
                    value={symptomScore}
                    onChange={(e) => setSymptomScore(Number(e.target.value))}
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="add-vital-label"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Key Vital Label
                  </label>
                  <input
                    id="add-vital-label"
                    type="text"
                    value={keyVitalLabel}
                    onChange={(e) => setKeyVitalLabel(e.target.value)}
                    placeholder="Resting SpO2"
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="add-vital-value"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Key Vital Value
                  </label>
                  <input
                    id="add-vital-value"
                    type="text"
                    value={keyVitalValue}
                    onChange={(e) => setKeyVitalValue(e.target.value)}
                    placeholder="97%"
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 items-end">
                <div className="lg:col-span-2">
                  <label
                    htmlFor="add-patient-note"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    Initial Tracking Note
                  </label>
                  <input
                    id="add-patient-note"
                    type="text"
                    value={patientNote}
                    onChange={(e) => setPatientNote(e.target.value)}
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div className="flex flex-wrap items-center gap-4 pb-1">
                  <label className="inline-flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={medicationTaken}
                      onChange={(e) => setMedicationTaken(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900"
                    />
                    Meds Taken
                  </label>
                  <label className="inline-flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={flagged}
                      onChange={(e) => setFlagged(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900"
                    />
                    Mark for Review
                  </label>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-slate-200 pt-4 grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Pending Investigations ({pendingInvestigations.length})
              </h3>
              <button
                type="button"
                onClick={handleAddInvestigationRow}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add Investigation
              </button>
            </div>

            {pendingInvestigations.length === 0 ? (
              <p className="text-xs text-slate-500">
                No pending investigations added. Click &ldquo;Add Investigation&rdquo; to add one.
              </p>
            ) : (
              <div className="space-y-2">
                {pendingInvestigations.map((row, index) => (
                  <div
                    key={row.id}
                    className="grid grid-cols-1 sm:grid-cols-[1.4fr_1fr_1.2fr_auto] gap-2 items-center"
                  >
                    <input
                      type="text"
                      value={row.testName}
                      onChange={(e) =>
                        handleUpdateInvestigationRow(row.id, 'testName', e.target.value)
                      }
                      placeholder={`Test / scan #${index + 1}`}
                      aria-label={`Pending investigation ${index + 1} name`}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
                    />
                    <input
                      type="date"
                      value={row.expectedDate}
                      onChange={(e) =>
                        handleUpdateInvestigationRow(
                          row.id,
                          'expectedDate',
                          e.target.value
                        )
                      }
                      aria-label={`Pending investigation ${index + 1} expected date`}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                    />
                    <input
                      type="text"
                      value={row.status}
                      onChange={(e) =>
                        handleUpdateInvestigationRow(row.id, 'status', e.target.value)
                      }
                      placeholder="Order status"
                      aria-label={`Pending investigation ${index + 1} status`}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => handleRemoveInvestigationRow(row.id)}
                      aria-label={`Remove pending investigation ${index + 1}`}
                      className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white p-1.5 text-slate-400 hover:border-red-200 hover:text-red-600 transition-colors cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Follow-Up Entries ({followUpEntries.length})
              </h3>
              <button
                type="button"
                onClick={handleAddFollowUpRow}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add Follow-Up Entry
              </button>
            </div>

            {followUpEntries.length === 0 ? (
              <p className="text-xs text-slate-500">
                No follow-up entries added. Click &ldquo;Add Follow-Up Entry&rdquo; to add one.
              </p>
            ) : (
              <div className="space-y-2">
                {followUpEntries.map((row, index) => (
                  <div
                    key={row.id}
                    className="grid grid-cols-1 sm:grid-cols-[1.4fr_1fr_1.2fr_auto] gap-2 items-center"
                  >
                    <input
                      type="text"
                      value={row.visitType}
                      onChange={(e) =>
                        handleUpdateFollowUpRow(row.id, 'visitType', e.target.value)
                      }
                      placeholder={`Clinic / telehealth visit #${index + 1}`}
                      aria-label={`Follow-up entry ${index + 1} visit type`}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
                    />
                    <input
                      type="date"
                      value={row.scheduledDate}
                      onChange={(e) =>
                        handleUpdateFollowUpRow(
                          row.id,
                          'scheduledDate',
                          e.target.value
                        )
                      }
                      aria-label={`Follow-up entry ${index + 1} scheduled date`}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 font-mono-tabular text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                    />
                    <input
                      type="text"
                      value={row.status}
                      onChange={(e) =>
                        handleUpdateFollowUpRow(row.id, 'status', e.target.value)
                      }
                      placeholder="Visit status"
                      aria-label={`Follow-up entry ${index + 1} status`}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => handleRemoveFollowUpRow(row.id)}
                      aria-label={`Remove follow-up entry ${index + 1}`}
                      className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white p-1.5 text-slate-400 hover:border-red-200 hover:text-red-600 transition-colors cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-200 pt-4">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-md border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
            Save Post-Discharge Patient
          </button>
        </div>
      </form>
    </section>
  );
}
