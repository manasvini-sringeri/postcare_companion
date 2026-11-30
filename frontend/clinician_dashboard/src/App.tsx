import { useEffect, useMemo, useRef, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { AddPatientPanel } from './components/AddPatientPanel';
import { AlertsPanel } from './components/AlertsPanel';
import { DisclaimerBanner } from './components/DisclaimerBanner';
import { PatientDetailPanel } from './components/PatientDetailPanel';
import { PatientTable } from './components/PatientTable';
import {
  deriveActiveAlerts,
  InMemoryMockPatientRepository,
} from './services/mockPatientRepository';
import type { PatientRecord } from './types/patient';
import { api } from './services/api';


interface DbPatient {
  patient_id: string;
  age_group: string | null;
  sex: string | null;
  diagnosis: string | null;
  discharge_date: string | null;
}

interface DbCheckin {
  checkin_id: number;
  patient_id: string;
  date: string;
  answers: {
    pain?: number;
    pain_score?: number;
    wellbeing?: string;
    difficulties?: string;
    temperature?: number;
    symptoms?: Record<string, boolean | string>;
    [key: string]: unknown;
  };
}



function mapDbPatientToRecord(
  patient: DbPatient,
  rawCheckins: DbCheckin[]
): PatientRecord {
  const sorted = [...rawCheckins].sort(
    (a, b) => a.date.localeCompare(b.date)
  );

  const checkIns = sorted.map((entry, index) => {
    const answers = entry.answers || {};
    const symptoms = answers.symptoms || {};

    const positiveSymptoms = Object.entries(symptoms).filter(
      ([, value]) =>
        value === true ||
        (typeof value === 'string' &&
          !['no', 'none', 'false', 'mild'].includes(value.toLowerCase()))
    );

    const pain = Number(answers.pain_score ?? answers.pain ?? 0);
    const temperature =
      answers.temperature == null ? null : Number(answers.temperature);

    const severeSymptom = positiveSymptoms.some(([name, value]) => {
      const symptomName = name.toLowerCase();
      return (
        (symptomName.includes('breathlessness') &&
          String(value).toLowerCase() === 'severe') ||
        symptomName.includes('chest_pain') ||
        (symptomName.includes('bleeding') &&
          String(value).toLowerCase() === 'severe')
      );
    });

    const symptomCount = positiveSymptoms.length;
    const symptomScore = severeSymptom ? 8 : symptomCount > 0 ? 4 : 0;

    const flagged =
      severeSymptom ||
      (temperature !== null && temperature >= 38) ||
      pain >= 7;

    const noteParts: string[] = [];

    if (answers.difficulties) {
      noteParts.push(String(answers.difficulties));
    }

    if (symptomCount > 0) {
      noteParts.push(
        positiveSymptoms
          .map(([name, value]) => `${name.replaceAll('_', ' ')}: ${value}`)
          .join(', ')
      );
    }

    if (answers.wellbeing) {
      noteParts.push(`Wellbeing: ${answers.wellbeing}`);
    }

    return {
      dayNumber: index + 1,
      checkinDate: entry.date,
      completed: true,
      medicationTaken: Boolean(
        answers.medication_taken ?? answers.medicationTaken ?? false
      ),
      symptomScore,
      symptomCount,
      painScore: pain,
      temperatureC: temperature,
      keyVitalLabel: 'Temperature',
      keyVitalValue:
        temperature === null ? '—' : `${temperature.toFixed(1)} °C`,
      patientNote: noteParts.join(' | ') || 'No additional note',
      flagged,
    };
  });

  const latest = checkIns[checkIns.length - 1];

  let riskLevel: 'Red' | 'Amber' | 'Green' = 'Green';

  if (latest?.flagged) {
    riskLevel = 'Red';
  } else if (
    latest &&
    (latest.symptomCount > 0 || latest.painScore >= 4)
  ) {
    riskLevel = 'Amber';
  }

  const dischargeDate = patient.discharge_date || new Date().toISOString().slice(0, 10);
  const daysSinceDischarge = Math.max(
    0,
    Math.floor(
      (new Date().getTime() - new Date(dischargeDate).getTime()) /
        (1000 * 60 * 60 * 24)
    )
  );

  return {
    patientId: patient.patient_id,
    riskLevel,
    primaryDiagnosis: patient.diagnosis || 'Diagnosis unavailable',
    dischargeDate,
    daysSinceDischarge,
    followUpDays: Math.max(14, checkIns.length),
    adherencePct: checkIns.length > 0 ? 100 : 0,
    carePathway: 'Post-Discharge Monitoring',
    dischargeSummary: 'Patient information retrieved from the live Patient App database.',
    checkIns,
    missedFollowUps: [],
    pendingInvestigations: [],
    mlRisk: {
      riskProbability: 0,
      riskTier: 'Low',
      modelNote: 'No validated ML risk prediction is connected to this live record.',
      topFactors: [],
    },
  };
}

function LiveCheckinsPanel() {
  const [patients, setPatients] = useState<DbPatient[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [checkins, setCheckins] = useState<DbCheckin[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadPatients = async () => {
    try {
      const data = await api.getDbPatients();
      setPatients(data);

      if (data.length > 0) {
        setSelectedId((current) =>
          data.some((p: DbPatient) => p.patient_id === current)
            ? current
            : data[0].patient_id
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load patients');
    }
  };

  const loadCheckins = async (patientId: string) => {
    if (!patientId) return;

    setLoading(true);
    setError('');

    try {
      const data = await api.getPatientCheckins(patientId);
      setCheckins(data);
    } catch (err) {
      setCheckins([]);
      setError(err instanceof Error ? err.message : 'Could not load check-ins');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadPatients();
  }, []);

  useEffect(() => {
    if (selectedId) {
      void loadCheckins(selectedId);
    }
  }, [selectedId]);

  const selectedPatient = patients.find(
    (p) => p.patient_id === selectedId
  );

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Live Patient Check-ins
          </h2>
          <p className="text-xs text-slate-500">
            Records retrieved directly from the Patient App database
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            void loadPatients();
            if (selectedId) void loadCheckins(selectedId);
          }}
          className="rounded-md border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-100"
        >
          Refresh
        </button>
      </div>

      <div className="mt-4">
        <label className="text-xs font-medium text-slate-600">
          Select patient
        </label>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          {patients.map((p) => (
            <option key={p.patient_id} value={p.patient_id}>
              {p.patient_id} — {p.diagnosis || 'Diagnosis unavailable'}
            </option>
          ))}
        </select>
      </div>

      {selectedPatient && (
        <div className="mt-3 rounded-md bg-slate-50 p-3 text-sm">
          **{selectedPatient.patient_id}**

          <p className="text-slate-600">
            Diagnosis: {selectedPatient.diagnosis || 'Not available'}
          </p>
          <p className="text-slate-600">
            Discharge date: {selectedPatient.discharge_date || 'Not available'}
          </p>
        </div>
      )}

      {loading && <p className="mt-4 text-sm">Loading check-ins...</p>}

      {error && (
        <p className="mt-4 text-sm text-red-700">{error}</p>
      )}

      {!loading && !error && checkins.length === 0 && (
        <p className="mt-4 text-sm text-slate-500">
          No check-ins recorded for this patient.
        </p>
      )}

      <div className="mt-4 space-y-3">
        {checkins.map((c) => (
          <div
            key={c.checkin_id}
            className="rounded-md border border-slate-200 p-4"
          >
            <div className="flex justify-between gap-3">
              <h3 className="font-semibold text-sm">
                Daily Check-in
              </h3>
              <span className="text-xs text-slate-500">{c.date}</span>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div>
                <p className="text-xs text-slate-500">Pain score</p>
                <p className="font-semibold">
                  {c.answers.pain_score ?? c.answers.pain ?? 'Not recorded'}
                </p>
              </div>

              <div>
                <p className="text-xs text-slate-500">Temperature</p>
                <p className="font-semibold">
                  {c.answers.temperature != null
                    ? `${c.answers.temperature} °C`
                    : 'Not recorded'}
                </p>
              </div>

              <div>
                <p className="text-xs text-slate-500">Wellbeing</p>
                <p className="font-semibold">
                  {c.answers.wellbeing ?? 'Not recorded'}
                </p>
              </div>
            </div>

            {c.answers.difficulties && (
              <p className="mt-3 text-sm">
                **Reported difficulties:** {c.answers.difficulties}
              </p>
            )}

            {c.answers.symptoms && (
              <div className="mt-3">
                <p className="mb-2 text-xs font-semibold text-slate-600">
                  Reported symptoms
                </p>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(c.answers.symptoms).map(([name, value]) => (
                    <span
                      key={name}
                      className="rounded bg-slate-100 px-2 py-1 text-xs"
                    >
                      {name.replaceAll('_', ' ')}: {String(value)}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

export default function App() {
  const repositoryRef = useRef<InMemoryMockPatientRepository | null>(null);
  if (!repositoryRef.current) {
    repositoryRef.current = new InMemoryMockPatientRepository(42);
  }

  // Auto-load 6 simulated patients on first run
  const [patients, setPatients] = useState<PatientRecord[]>(() =>
    repositoryRef.current!.loadPatients(false)
  );
  useEffect(() => {
  let cancelled = false;

  async function loadLivePatients() {
    try {
      const dbPatients: DbPatient[] = await api.getDbPatients();

      const livePatients = await Promise.all(
        dbPatients.map(async (patient) => {
          try {
            const checkins: DbCheckin[] =
              await api.getPatientCheckins(patient.patient_id);

            return mapDbPatientToRecord(patient, checkins);
          } catch {
            return mapDbPatientToRecord(patient, []);
          }
        })
      );

      if (!cancelled) {
        setPatients((current) => {
          const liveIds = new Set(
            livePatients.map((patient) => patient.patientId)
          );

          const demoOnly = current.filter(
            (patient) => !liveIds.has(patient.patientId)
          );

          return [...livePatients, ...demoOnly];
        });
      }
    } catch (error) {
      console.error("Could not load live patients:", error);
    }
  }

  void loadLivePatients();

  return () => {
    cancelled = true;
  };
}, []);

  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(
    () => patients[0]?.patientId ?? null
  );
  const [acknowledgedMap, setAcknowledgedMap] = useState<Record<string, string>>(
    {}
  );
  const [isAddFormOpen, setIsAddFormOpen] = useState(false);

  const handleLoadSimulatedPatients = () => {
    const refreshed = repositoryRef.current!.loadPatients(true);
    setPatients(refreshed);
    setSelectedPatientId(refreshed[0]?.patientId ?? null);
    setAcknowledgedMap({});
    setIsAddFormOpen(false);
  };

  const handleAddPatient = (newPatient: PatientRecord) => {
    const updated = repositoryRef.current!.addPatient(newPatient);
    setPatients(updated);
    setSelectedPatientId(newPatient.patientId);
    setIsAddFormOpen(false);
  };

  const handleAcknowledgeAlert = (alertId: string) => {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    setAcknowledgedMap((prev) => ({
      ...prev,
      [alertId]: `${now.toISOString().slice(0, 10)} ${hh}:${mm}`,
    }));
  };

  const alerts = useMemo(() => deriveActiveAlerts(patients), [patients]);

  const activePatient = useMemo(
    () =>
      patients.find((p) => p.patientId === selectedPatientId) ??
      patients[0] ??
      null,
    [patients, selectedPatientId]
  );

  const summary = useMemo(() => {
    const red = patients.filter((p) => p.riskLevel === 'Red').length;
    const amber = patients.filter((p) => p.riskLevel === 'Amber').length;
    const green = patients.filter((p) => p.riskLevel === 'Green').length;
    const meanAdherence = patients.length
      ? Math.round(
          patients.reduce((acc, p) => acc + p.adherencePct, 0) / patients.length
        )
      : 0;
    return { red, amber, green, meanAdherence };
  }, [patients]);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-8 px-6 py-3.5">
          <a
            href="#top"
            className="font-display text-base font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0"
          >
            PostCare Companion
          </a>

          <span className="text-sm font-medium text-slate-900 border-b-2 border-slate-900 pb-0.5 whitespace-nowrap shrink-0">
            Clinician Dashboard
          </span>

          <div className="shrink-0">
            <button
              type="button"
              onClick={handleLoadSimulatedPatients}
              className="rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Load Simulated Patients
            </button>
          </div>
        </div>
      </header>

      <main id="top" className="mx-auto flex max-w-6xl flex-col gap-6 px-6 py-6">
        <DisclaimerBanner position="top" />

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              Post-Hospital Discharge Dashboard
            </h1>
          </div>

          <button
            type="button"
            onClick={() => setIsAddFormOpen((prev) => !prev)}
            aria-expanded={isAddFormOpen}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <UserPlus className="h-3.5 w-3.5 text-slate-700" aria-hidden="true" />
            {isAddFormOpen ? 'Close Intake Form' : 'Add Patient After Discharge'}
          </button>
        </div>

        {isAddFormOpen && (
          <AddPatientPanel
            existingIds={patients.map((p) => p.patientId)}
            onAddPatient={handleAddPatient}
            onCancel={() => setIsAddFormOpen(false)}
          />
        )}
            <section
              aria-label="Cohort Summary"
              className="grid grid-cols-2 sm:grid-cols-5 rounded-lg border border-slate-200 bg-white divide-y sm:divide-y-0 sm:divide-x divide-slate-200"
            >
              <div className="px-4 py-3.5">
                <p className="text-xs text-slate-500">Monitored Cohort</p>
                <p className="mt-1 font-mono-tabular text-xl font-semibold text-slate-900">
                  {patients.length}
                </p>
              </div>
              <div className="px-4 py-3.5">
                <p className="text-xs text-slate-500">High Risk</p>
                <p className="mt-1 font-mono-tabular text-xl font-semibold text-red-700">
                  {summary.red}
                </p>
              </div>
              <div className="px-4 py-3.5">
                <p className="text-xs text-slate-500">Moderate Risk</p>
                <p className="mt-1 font-mono-tabular text-xl font-semibold text-amber-700">
                  {summary.amber}
                </p>
              </div>
              <div className="px-4 py-3.5">
                <p className="text-xs text-slate-500">Low Risk</p>
                <p className="mt-1 font-mono-tabular text-xl font-semibold text-emerald-700">
                  {summary.green}
                </p>
              </div>
              <div className="col-span-2 sm:col-span-1 px-4 py-3.5">
                <p className="text-xs text-slate-500">Mean Adherence</p>
                <p className="mt-1 font-mono-tabular text-xl font-semibold text-slate-900">
                  {summary.meanAdherence}%
                </p>
              </div>
            </section>

          <LiveCheckinsPanel />
          
            <AlertsPanel
              alerts={alerts}
              acknowledgedMap={acknowledgedMap}
              onAcknowledge={handleAcknowledgeAlert}
              onSelectPatient={(id) => setSelectedPatientId(id)}
            />

            <PatientTable
              patients={patients}
              selectedPatientId={activePatient?.patientId ?? null}
              onSelectPatient={(id) => setSelectedPatientId(id)}
            />

            {activePatient && (
              <PatientDetailPanel
                patient={activePatient}
                patients={patients}
                onSelectPatient={(id) => setSelectedPatientId(id)}
              />
            )}

        <DisclaimerBanner position="bottom" />
      </main>
    </div>
  );
}
