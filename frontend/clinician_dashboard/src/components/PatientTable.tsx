import { AlertOctagon, AlertTriangle, CheckCircle2 } from 'lucide-react';
import type { PatientRecord, RiskLevel } from '../types/patient';

interface PatientTableProps {
  patients: PatientRecord[];
  selectedPatientId: string | null;
  onSelectPatient: (patientId: string) => void;
}

const RISK_TEXT_STYLE: Record<RiskLevel, string> = {
  Red: 'text-red-700 font-semibold',
  Amber: 'text-amber-700 font-semibold',
  Green: 'text-emerald-700 font-semibold',
};

const RISK_DISPLAY_LABEL: Record<RiskLevel, string> = {
  Red: 'High',
  Amber: 'Moderate',
  Green: 'Low',
};

function RiskMarker({ level }: { level: RiskLevel }) {
  if (level === 'Red') {
    return <AlertOctagon className="h-4 w-4 text-red-600 shrink-0" aria-hidden="true" />;
  }
  if (level === 'Amber') {
    return <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" aria-hidden="true" />;
  }
  return <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" aria-hidden="true" />;
}

export function PatientTable({
  patients,
  selectedPatientId,
  onSelectPatient,
}: PatientTableProps) {
  return (
    <section
      aria-labelledby="patient-queue-heading"
      className="rounded-lg border border-slate-200 bg-white overflow-hidden"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-3.5">
        <div>
          <h2
            id="patient-queue-heading"
            className="text-base font-semibold text-slate-900"
          >
            Post-Discharge Patient Queue
          </h2>
        </div>
        <span className="font-mono-tabular text-xs text-slate-500">
          {patients.length} patients loaded
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600">
              <th scope="col" className="px-5 py-2.5">
                Patient ID
              </th>
              <th scope="col" className="px-4 py-2.5">
                Risk Level
              </th>
              <th scope="col" className="px-4 py-2.5">
                Primary Diagnosis
              </th>
              <th scope="col" className="px-4 py-2.5 text-right">
                Days Since Discharge
              </th>
              <th scope="col" className="px-5 py-2.5 text-right">
                Adherence %
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {patients.map((patient) => {
              const isSelected = patient.patientId === selectedPatientId;
              return (
                <tr
                  key={patient.patientId}
                  onClick={() => onSelectPatient(patient.patientId)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      onSelectPatient(patient.patientId);
                    }
                  }}
                  tabIndex={0}
                  aria-selected={isSelected}
                  className={`h-11 cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-slate-900 ${
                    isSelected
                      ? 'bg-slate-100/90'
                      : 'bg-white hover:bg-slate-50'
                  }`}
                >
                  <td className="px-5 py-2.5 font-mono-tabular text-xs font-semibold text-slate-900 whitespace-nowrap">
                    {patient.patientId}
                    {isSelected && (
                      <span className="ml-2 text-slate-500 font-sans font-normal">
                        · Active
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 whitespace-nowrap">
                    <span className={`inline-flex items-center gap-1.5 text-xs ${RISK_TEXT_STYLE[patient.riskLevel]}`}>
                      <RiskMarker level={patient.riskLevel} />
                      <span>{RISK_DISPLAY_LABEL[patient.riskLevel]}</span>
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-slate-800">
                    {patient.primaryDiagnosis}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono-tabular text-slate-700 whitespace-nowrap">
                    {patient.daysSinceDischarge} d
                  </td>
                  <td className="px-5 py-2.5 text-right font-mono-tabular font-medium text-slate-900 whitespace-nowrap">
                    {patient.adherencePct}%
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
