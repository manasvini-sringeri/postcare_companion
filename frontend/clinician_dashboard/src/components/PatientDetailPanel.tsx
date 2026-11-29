import { useMemo, useState } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Search,
  X,
} from 'lucide-react';
import type { PatientRecord, RiskLevel } from '../types/patient';

interface PatientDetailPanelProps {
  patient: PatientRecord;
  patients: PatientRecord[];
  onSelectPatient: (patientId: string) => void;
}

type TrendMetric = 'pain' | 'temperature' | 'symptoms' | 'adherence';

const RISK_LABEL_COLOR: Record<RiskLevel, string> = {
  Red: 'text-red-700',
  Amber: 'text-amber-700',
  Green: 'text-emerald-700',
};

const RISK_DISPLAY_LABEL: Record<RiskLevel, string> = {
  Red: 'High',
  Amber: 'Moderate',
  Green: 'Low',
};

interface TrendPoint {
  dayNumber: number;
  dayLabel: string;
  date: string;
  completed: boolean;
  painScore: number | null;
  temperatureC: number | null;
  feverish: boolean;
  symptomCount: number | null;
  adherencePct: number;
}

function buildTrendSeries(patient: PatientRecord): TrendPoint[] {
  let completedSoFar = 0;
  let medsSoFar = 0;

  return patient.checkIns.map((c, idx) => {
    if (c.completed) completedSoFar += 1;
    if (c.medicationTaken) medsSoFar += 1;
    const adherencePct = Math.round(
      ((completedSoFar + medsSoFar) / ((idx + 1) * 2)) * 100
    );

    return {
      dayNumber: c.dayNumber,
      dayLabel: `D${String(c.dayNumber).padStart(2, '0')}`,
      date: c.checkinDate,
      completed: c.completed,
      painScore: c.completed ? c.painScore : null,
      temperatureC: c.completed ? c.temperatureC : null,
      feverish:
        c.completed && c.temperatureC !== null && c.temperatureC >= 38.0,
      symptomCount: c.completed ? c.symptomCount : null,
      adherencePct,
    };
  });
}

const METRIC_META: Record<
  TrendMetric,
  {
    label: string;
    yAxisLabel: string;
    min: number;
    max: number;
    ticks: number[];
    formatValue: (v: number) => string;
  }
> = {
  pain: {
    label: 'Pain Score (0-10)',
    yAxisLabel: 'Pain Score (0–10)',
    min: 0,
    max: 10,
    ticks: [0, 5, 10],
    formatValue: (v) => `${v}/10`,
  },
  temperature: {
    label: 'Temperature',
    yAxisLabel: 'Temperature (°C)',
    min: 35.5,
    max: 39.5,
    ticks: [36.0, 37.0, 38.0, 39.0],
    formatValue: (v) => `${v.toFixed(1)}°C`,
  },
  symptoms: {
    label: 'Symptom Count',
    yAxisLabel: 'Reported Symptoms',
    min: 0,
    max: 6,
    ticks: [0, 2, 4, 6],
    formatValue: (v) => `${v}`,
  },
  adherence: {
    label: 'Adherence % Over Time',
    yAxisLabel: 'Cumulative Adherence (%)',
    min: 0,
    max: 100,
    ticks: [0, 50, 100],
    formatValue: (v) => `${v}%`,
  },
};

function VitalsRecoveryTrendChart({ patient }: { patient: PatientRecord }) {
  const [activeMetric, setActiveMetric] = useState<TrendMetric>('pain');
  const [hoveredDay, setHoveredDay] = useState<number | null>(null);

  const series = useMemo(() => buildTrendSeries(patient), [patient]);
  const completedCount = patient.checkIns.filter((c) => c.completed).length;
  const meta = METRIC_META[activeMetric];

  if (patient.checkIns.length === 0) {
    return (
      <div className="rounded-md border border-slate-200 bg-slate-50 px-4 py-8 text-center">
        <p className="text-sm font-medium text-slate-800">
          No check-in data available for {patient.patientId}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Daily pain, temperature, symptom count, and adherence trends will appear once simulated or recorded check-ins are present.
        </p>
      </div>
    );
  }

  const requiresCompleted = activeMetric !== 'adherence';
  const showNoCompletedEmpty = requiresCompleted && completedCount === 0;

  const width = 580;
  const height = 190;
  const padLeft = 44;
  const padRight = 18;
  const padTop = 18;
  const padBottom = 28;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const maxDay = Math.max(
    patient.followUpDays,
    patient.checkIns[patient.checkIns.length - 1]?.dayNumber ?? 1,
    1
  );
  const maxDayLabel = `D${String(maxDay).padStart(2, '0')}`;

  const toX = (dayNumber: number) =>
    padLeft +
    ((dayNumber - 1) / Math.max(1, maxDay - 1)) * plotW;
  const toY = (val: number) => {
    const ratio = (val - meta.min) / Math.max(0.001, meta.max - meta.min);
    return padTop + plotH - ratio * plotH;
  };

  const getValue = (pt: TrendPoint): number | null => {
    switch (activeMetric) {
      case 'pain':
        return pt.painScore;
      case 'temperature':
        return pt.temperatureC;
      case 'symptoms':
        return pt.symptomCount;
      case 'adherence':
        return pt.adherencePct;
    }
  };

  const validPoints = series
    .map((pt) => {
      const v = getValue(pt);
      return v !== null
        ? {
            x: toX(pt.dayNumber),
            y: toY(v),
            val: v,
            pt,
          }
        : null;
    })
    .filter((item): item is NonNullable<typeof item> => item !== null);

  const linePath = validPoints
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(' ');

  const hoveredPoint =
    validPoints.find((p) => p.pt.dayNumber === hoveredDay) ??
    validPoints[validPoints.length - 1] ??
    null;

  return (
    <div className="w-full">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Vitals &amp; Recovery Trend Chart — {patient.patientId}
          </h3>
        </div>

        <div
          role="tablist"
          aria-label="Vitals and recovery trend metric selector"
          className="inline-flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1"
        >
          {(Object.keys(METRIC_META) as TrendMetric[]).map((key) => {
            const isActive = activeMetric === key;
            return (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => {
                  setActiveMetric(key);
                  setHoveredDay(null);
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  isActive
                    ? 'bg-white text-slate-900 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {METRIC_META[key].label}
              </button>
            );
          })}
        </div>
      </div>

      {showNoCompletedEmpty ? (
        <div className="rounded-md border border-slate-200 bg-slate-50 px-4 py-8 text-center">
          <p className="text-sm font-medium text-slate-800">
            No completed check-ins recorded for {meta.label}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Switch to Adherence % Over Time or wait until the patient completes a daily check-in.
          </p>
        </div>
      ) : (
        <div>
          <div className="mb-1.5 flex items-center justify-between text-xs text-slate-500">
            <span>{meta.yAxisLabel}</span>
            {hoveredPoint && (
              <span className="font-mono-tabular text-slate-700">
                {hoveredPoint.pt.dayLabel} ({hoveredPoint.pt.date}):{' '}
                <strong className="text-slate-900">
                  {meta.formatValue(hoveredPoint.val)}
                </strong>
                {activeMetric === 'temperature' && (
                  <span
                    className={`ml-1.5 font-sans font-medium ${
                      hoveredPoint.pt.feverish
                        ? 'text-red-700'
                        : 'text-emerald-700'
                    }`}
                  >
                    ({hoveredPoint.pt.feverish ? 'Feverish' : 'Afebrile'})
                  </span>
                )}
              </span>
            )}
          </div>

          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="w-full h-48 overflow-visible"
            role="img"
            aria-label={`${meta.label} ${patient.followUpDays}-day chart for ${patient.patientId}`}
          >
            {meta.ticks.map((tick) => {
              const y = toY(tick);
              const isFeverThreshold =
                activeMetric === 'temperature' && tick === 38.0;
              return (
                <g key={tick}>
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={width - padRight}
                    y2={y}
                    stroke={isFeverThreshold ? '#DC2626' : '#E2E8F0'}
                    strokeWidth="1"
                    strokeDasharray={isFeverThreshold ? '4 3' : undefined}
                  />
                  <text
                    x={padLeft - 8}
                    y={y + 3}
                    textAnchor="end"
                    className={`text-[10px] font-mono ${
                      isFeverThreshold ? 'fill-red-600 font-semibold' : 'fill-slate-400'
                    }`}
                  >
                    {activeMetric === 'temperature' ? tick.toFixed(1) : tick}
                  </text>
                </g>
              );
            })}

            {activeMetric === 'temperature' && (
              <text
                x={width - padRight}
                y={toY(38.0) - 5}
                textAnchor="end"
                className="fill-red-600 text-[9px] font-medium"
              >
                Feverish ≥38.0°C
              </text>
            )}

            {linePath && (
              <path
                d={linePath}
                fill="none"
                stroke="#0F172A"
                strokeWidth="2"
              />
            )}

            {validPoints.map((p) => {
              const isFeverPoint =
                activeMetric === 'temperature' && p.pt.feverish;
              const isHighlighted =
                hoveredPoint?.pt.dayNumber === p.pt.dayNumber;
              return (
                <circle
                  key={p.pt.dayNumber}
                  cx={p.x}
                  cy={p.y}
                  r={isHighlighted ? 5 : isFeverPoint ? 4 : 3}
                  fill={isFeverPoint ? '#DC2626' : '#0F172A'}
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredDay(p.pt.dayNumber)}
                  onMouseLeave={() => setHoveredDay(null)}
                />
              );
            })}

            {Array.from({ length: maxDay }, (_, idx) => idx + 1)
              .filter((dayNum) => {
                if (maxDay <= 7) return true;
                const step = Math.max(2, Math.ceil(maxDay / 5));
                return dayNum === 1 || dayNum === maxDay || dayNum % step === 0;
              })
              .map((dayNum) => (
                <text
                  key={dayNum}
                  x={toX(dayNum)}
                  y={height - 10}
                  textAnchor="middle"
                  className="fill-slate-400 text-[10px] font-mono"
                >
                  {`D${String(dayNum).padStart(2, '0')}`}
                </text>
              ))}

            <text
              x={padLeft + plotW / 2}
              y={height}
              textAnchor="middle"
              className="fill-slate-400 text-[10px]"
            >
              Monitoring Day (D01–{maxDayLabel})
            </text>
          </svg>
        </div>
      )}
    </div>
  );
}

export function PatientDetailPanel({
  patient,
  patients,
  onSelectPatient,
}: PatientDetailPanelProps) {
  const [searchQuery, setSearchQuery] = useState('');

  const completedCount = patient.checkIns.filter((c) => c.completed).length;
  const medsCount = patient.checkIns.filter((c) => c.medicationTaken).length;
  const flaggedCount = patient.checkIns.filter((c) => c.flagged).length;
  const feverCount = patient.checkIns.filter(
    (c) => c.completed && c.temperatureC !== null && c.temperatureC >= 38.0
  ).length;
  const vitalLabel = patient.checkIns[0]?.keyVitalLabel ?? 'Key Vital';

  const filterPatients = (query: string) => {
    const q = query.trim().toLowerCase();
    if (!q) return patients;
    return patients.filter(
      (p) =>
        p.patientId.toLowerCase().includes(q) ||
        p.primaryDiagnosis.toLowerCase().includes(q) ||
        p.carePathway.toLowerCase().includes(q) ||
        RISK_DISPLAY_LABEL[p.riskLevel].toLowerCase().includes(q) ||
        p.riskLevel.toLowerCase().includes(q)
    );
  };

  const filteredPatients = useMemo(
    () => filterPatients(searchQuery),
    [patients, searchQuery]
  );

  const handleSearchChange = (nextQuery: string) => {
    setSearchQuery(nextQuery);
    const matches = filterPatients(nextQuery);
    if (
      matches.length > 0 &&
      !matches.some((p) => p.patientId === patient.patientId)
    ) {
      onSelectPatient(matches[0].patientId);
    }
  };

  const navList = filteredPatients.length > 0 ? filteredPatients : patients;
  const currentIdx = navList.findIndex((p) => p.patientId === patient.patientId);
  const hasPrev = currentIdx > 0;
  const hasNext = currentIdx >= 0 && currentIdx < navList.length - 1;

  return (
    <section
      aria-labelledby="active-patient-heading"
      className="rounded-lg border border-slate-200 bg-white overflow-hidden"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50/70 px-5 py-2.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <label
            htmlFor="detail-patient-switcher"
            className="text-base font-bold text-slate-600 whitespace-nowrap"
          >
            Patient Information &amp; Tracking
          </label>

          <div className="relative flex items-center">
            <Search
              className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-400"
              aria-hidden="true"
            />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => handleSearchChange(e.target.value)}
              placeholder="Search ID, diagnosis, risk…"
              aria-label="Search Patient Information & Tracking"
              className="w-48 sm:w-56 rounded-md border border-slate-300 bg-white py-1.5 pl-8 pr-7 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                aria-label="Clear patient search"
                className="absolute right-2 text-slate-400 hover:text-slate-700 cursor-pointer"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>

          {filteredPatients.length === 0 ? (
            <span className="text-xs text-amber-700 font-medium">
              No matching patients
            </span>
          ) : (
            <select
              id="detail-patient-switcher"
              value={patient.patientId}
              onChange={(e) => onSelectPatient(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900 focus:border-slate-900 focus:outline-none cursor-pointer"
            >
              {filteredPatients.map((p) => (
                <option key={p.patientId} value={p.patientId}>
                  {p.patientId} · {RISK_DISPLAY_LABEL[p.riskLevel]} · {p.primaryDiagnosis}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <span className="font-mono-tabular text-xs text-slate-500 mr-1">
            {currentIdx + 1} / {navList.length}
          </span>
          <button
            type="button"
            disabled={!hasPrev}
            onClick={() => hasPrev && onSelectPatient(navList[currentIdx - 1].patientId)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Prev
          </button>
          <button
            type="button"
            disabled={!hasNext}
            onClick={() => hasNext && onSelectPatient(navList[currentIdx + 1].patientId)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            Next
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="border-b border-slate-200 px-5 py-4">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <div>
            <div className="flex items-center gap-2.5">
              <h2
                id="active-patient-heading"
                className="text-lg font-semibold text-slate-900 font-mono-tabular"
              >
                {patient.patientId}
              </h2>
              <span aria-hidden="true" className="text-slate-300">
                /
              </span>
              <span
                className={`inline-flex items-center gap-1.5 text-sm font-semibold ${RISK_LABEL_COLOR[patient.riskLevel]}`}
              >
                {patient.riskLevel === 'Red' && (
                  <AlertOctagon className="h-4 w-4" aria-hidden="true" />
                )}
                {patient.riskLevel === 'Amber' && (
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                )}
                {patient.riskLevel === 'Green' && (
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                )}
                {RISK_DISPLAY_LABEL[patient.riskLevel]} Risk
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              {patient.primaryDiagnosis}
              <span className="mx-2 text-slate-300" aria-hidden="true">
                ·
              </span>
              {patient.carePathway}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-6 text-xs text-slate-500">
            <div>
              <span className="block text-slate-400">Discharge Date</span>
              <span className="font-mono-tabular text-sm font-medium text-slate-900">
                {patient.dischargeDate}
              </span>
            </div>
            <div>
              <span className="block text-slate-400">Days Since Discharge</span>
              <span className="font-mono-tabular text-sm font-medium text-slate-900">
                {patient.daysSinceDischarge} days
              </span>
            </div>
            <div>
              <span className="block text-slate-400">Follow-Up Plan</span>
              <span className="font-mono-tabular text-sm font-medium text-slate-900">
                {patient.followUpDays} days
              </span>
            </div>
            <div>
              <span className="block text-slate-400">
                {patient.followUpDays}-Day Adherence
              </span>
              <span className="font-mono-tabular text-sm font-semibold text-slate-900">
                {patient.adherencePct}%
              </span>
            </div>
          </div>
        </div>

        <p className="mt-3 text-sm leading-relaxed text-slate-700 border-t border-slate-100 pt-3">
          <span className="font-medium text-slate-900">Discharge Summary: </span>
          {patient.dischargeSummary}
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 border-b border-slate-200 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
        <div className="lg:col-span-2 p-5">
          <VitalsRecoveryTrendChart patient={patient} />
        </div>
        <div className="p-5 flex flex-col justify-center gap-3 text-sm">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            {patient.followUpDays}-Day Check-In Rollup
          </h3>
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <span className="text-slate-600">Completed Check-Ins</span>
            <span className="font-mono-tabular font-semibold text-slate-900">
              {completedCount} / {patient.followUpDays}
            </span>
          </div>
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <span className="text-slate-600">Medications Logged</span>
            <span className="font-mono-tabular font-semibold text-slate-900">
              {medsCount} / {patient.followUpDays}
            </span>
          </div>
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <span className="text-slate-600">Feverish Days (≥38.0°C)</span>
            <span
              className={`font-mono-tabular font-semibold ${
                feverCount > 0 ? 'text-red-700' : 'text-emerald-700'
              }`}
            >
              {feverCount}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-600">Critical Alerts</span>
            <span
              className={`font-mono-tabular font-semibold ${
                flaggedCount > 0 ? 'text-red-700' : 'text-emerald-700'
              }`}
            >
              {flaggedCount}
            </span>
          </div>
        </div>
      </div>

      {patient.checkIns.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 font-medium text-slate-600">
                <th scope="col" className="px-4 py-2.5">
                  Day
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Date
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Check-In
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Meds
                </th>
                <th scope="col" className="px-3 py-2.5 text-right">
                  Symptoms
                </th>
                <th scope="col" className="px-3 py-2.5 text-right">
                  Pain
                </th>
                <th scope="col" className="px-3 py-2.5 text-right">
                  Temp (°C)
                </th>
                <th scope="col" className="px-3 py-2.5 text-right">
                  {vitalLabel}
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Status
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Patient Note
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {patient.checkIns.map((entry) => (
                <tr
                  key={entry.dayNumber}
                  className={entry.flagged ? 'bg-red-50/40' : 'bg-white'}
                >
                  <td className="px-4 py-2 font-mono-tabular font-medium text-slate-900 whitespace-nowrap">
                    Day {entry.dayNumber}
                  </td>
                  <td className="px-3 py-2 font-mono-tabular text-slate-600 whitespace-nowrap">
                    {entry.checkinDate}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap text-slate-700">
                    {entry.completed ? 'Completed' : 'Missed'}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap text-slate-700">
                    {entry.medicationTaken ? 'Yes' : 'No'}
                  </td>
                  <td className="px-3 py-2 text-right font-mono-tabular text-slate-800 whitespace-nowrap">
                    {entry.completed ? entry.symptomCount : '—'}
                  </td>
                  <td className="px-3 py-2 text-right font-mono-tabular text-slate-800 whitespace-nowrap">
                    {entry.completed ? `${entry.painScore}/10` : '—'}
                  </td>
                  <td className="px-3 py-2 text-right font-mono-tabular text-slate-800 whitespace-nowrap">
                    {entry.temperatureC !== null ? entry.temperatureC.toFixed(1) : '—'}
                  </td>
                  <td className="px-3 py-2 text-right font-mono-tabular text-slate-800 whitespace-nowrap">
                    {entry.keyVitalValue}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap">
                    {entry.flagged ? (
                      <span className="font-medium text-red-700">Marked for Review</span>
                    ) : (
                      <span className="text-slate-500">Nominal</span>
                    )}
                  </td>
                  <td className="px-4 py-2 text-slate-700 min-w-[240px]">
                    {entry.patientNote}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="border-t border-slate-200">
        <div className="p-5 space-y-5">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Missed Follow-Ups &amp; Pending Investigations — {patient.patientId}
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Scheduled care touchpoints and diagnostic orders awaiting completion
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                Missed Follow-Up Appointments
              </h4>
              {patient.missedFollowUps.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No missed follow-up appointments recorded for this patient.
                </p>
              ) : (
                <div className="overflow-x-auto border border-slate-200 rounded-md">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 font-medium text-slate-600">
                        <th scope="col" className="px-3 py-2">
                          Visit Type
                        </th>
                        <th scope="col" className="px-3 py-2">
                          Scheduled Date
                        </th>
                        <th scope="col" className="px-3 py-2">
                          Status
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {patient.missedFollowUps.map((fu, idx) => (
                        <tr key={`${fu.visitType}-${fu.scheduledDate}-${idx}`}>
                          <td className="px-3 py-2 font-medium text-slate-900">
                            {fu.visitType}
                          </td>
                          <td className="px-3 py-2 font-mono-tabular text-slate-600 whitespace-nowrap">
                            {fu.scheduledDate}
                          </td>
                          <td className="px-3 py-2 text-amber-800 font-medium">
                            {fu.status}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                Pending Investigations
              </h4>
              {patient.pendingInvestigations.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No pending investigations or lab orders for this patient.
                </p>
              ) : (
                <div className="overflow-x-auto border border-slate-200 rounded-md">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 font-medium text-slate-600">
                        <th scope="col" className="px-3 py-2">
                          Test / Scan Name
                        </th>
                        <th scope="col" className="px-3 py-2">
                          Expected Date
                        </th>
                        <th scope="col" className="px-3 py-2">
                          Status
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {patient.pendingInvestigations.map((inv, idx) => (
                        <tr key={`${inv.testName}-${inv.expectedDate}-${idx}`}>
                          <td className="px-3 py-2 font-medium text-slate-900">
                            {inv.testName}
                          </td>
                          <td className="px-3 py-2 font-mono-tabular text-slate-600 whitespace-nowrap">
                            {inv.expectedDate}
                          </td>
                          <td className="px-3 py-2 text-slate-700">
                            {inv.status}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
