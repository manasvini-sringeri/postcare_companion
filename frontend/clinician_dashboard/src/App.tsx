import { useMemo, useRef, useState } from 'react';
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

export default function App() {
  const repositoryRef = useRef<InMemoryMockPatientRepository | null>(null);
  if (!repositoryRef.current) {
    repositoryRef.current = new InMemoryMockPatientRepository(42);
  }

  // Auto-load 6 simulated patients on first run
  const [patients, setPatients] = useState<PatientRecord[]>(() =>
    repositoryRef.current!.loadPatients(false)
  );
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
