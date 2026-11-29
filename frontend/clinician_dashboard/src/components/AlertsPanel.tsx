import { useState } from 'react';
import { AlertOctagon, AlertTriangle, Check } from 'lucide-react';
import type { AlertSeverity, ClinicalAlert } from '../types/patient';

interface AlertsPanelProps {
  alerts: ClinicalAlert[];
  acknowledgedMap: Record<string, string>;
  onAcknowledge: (alertId: string) => void;
  onSelectPatient: (patientId: string) => void;
}

const SEVERITY_TEXT_CLASS: Record<AlertSeverity, string> = {
  Red: 'text-red-700 font-semibold',
  Amber: 'text-amber-700 font-semibold',
};

const SEVERITY_DISPLAY_LABEL: Record<AlertSeverity, string> = {
  Red: 'High',
  Amber: 'Moderate',
};

function SeverityIcon({ level }: { level: AlertSeverity }) {
  if (level === 'Red') {
    return <AlertOctagon className="h-4 w-4 text-red-600 shrink-0" aria-hidden="true" />;
  }
  return <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" aria-hidden="true" />;
}

export function AlertsPanel({
  alerts,
  acknowledgedMap,
  onAcknowledge,
  onSelectPatient,
}: AlertsPanelProps) {
  const [showAcknowledged, setShowAcknowledged] = useState(false);

  const activeAlerts = alerts.filter((a) => !(a.alertId in acknowledgedMap));
  const acknowledgedAlerts = alerts.filter((a) => a.alertId in acknowledgedMap);

  return (
    <section
      aria-labelledby="alerts-panel-heading"
      className="rounded-lg border border-slate-200 bg-white overflow-hidden"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3.5">
        <div>
          <h2
            id="alerts-panel-heading"
            className="text-base font-semibold text-slate-900"
          >
            Active Alerts Panel
            <span className="ml-2 font-mono-tabular text-xs font-normal text-slate-500">
              {activeAlerts.length} unacknowledged
            </span>
          </h2>
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={showAcknowledged}
            onChange={(e) => setShowAcknowledged(e.target.checked)}
            className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900 focus:ring-slate-900"
          />
          <span>
            View acknowledged alerts ({acknowledgedAlerts.length})
          </span>
        </label>
      </div>

      {activeAlerts.length === 0 ? (
        <div className="flex items-center gap-2 px-5 py-4 text-sm text-emerald-800 bg-emerald-50/50">
          <Check className="h-4 w-4 text-emerald-600 shrink-0" aria-hidden="true" />
          <span>All active Red and Amber alerts have been acknowledged.</span>
        </div>
      ) : (
        <ul className="divide-y divide-slate-100">
          {activeAlerts.map((alert) => (
            <li
              key={alert.alertId}
              className="flex flex-wrap items-center justify-between gap-4 px-5 py-3 hover:bg-slate-50/70 transition-colors"
            >
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 min-w-0 flex-1">
                <div className="flex items-center gap-2.5 shrink-0 w-36">
                  <span
                    className={`inline-flex items-center gap-1.5 text-xs ${SEVERITY_TEXT_CLASS[alert.riskLevel]}`}
                  >
                    <SeverityIcon level={alert.riskLevel} />
                    <span>{SEVERITY_DISPLAY_LABEL[alert.riskLevel]}</span>
                  </span>
                  <span className="text-slate-300" aria-hidden="true">
                    ·
                  </span>
                  <button
                    type="button"
                    onClick={() => onSelectPatient(alert.patientId)}
                    className="font-mono-tabular text-xs font-semibold text-slate-900 underline decoration-slate-300 underline-offset-2 hover:decoration-slate-900 cursor-pointer"
                  >
                    {alert.patientId}
                  </button>
                </div>

                <p className="text-sm font-medium text-slate-900 min-w-[220px] flex-1">
                  {alert.reason}
                </p>

                <div className="font-mono-tabular text-xs text-slate-500 whitespace-nowrap shrink-0">
                  Day {alert.dayNumber}
                  <span className="mx-1.5 text-slate-300" aria-hidden="true">
                    ·
                  </span>
                  {alert.timestamp}
                </div>
              </div>

              <button
                type="button"
                onClick={() => onAcknowledge(alert.alertId)}
                className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                Acknowledge
              </button>
            </li>
          ))}
        </ul>
      )}

      {showAcknowledged && (
        <div className="border-t border-slate-200 bg-slate-50/60">
          <div className="px-5 py-2.5 border-b border-slate-200/80 text-xs font-semibold text-slate-600">
            Acknowledged Alerts ({acknowledgedAlerts.length})
          </div>
          {acknowledgedAlerts.length === 0 ? (
            <p className="px-5 py-3 text-xs text-slate-500">
              No alerts have been acknowledged in this session yet.
            </p>
          ) : (
            <ul className="divide-y divide-slate-200/70">
              {acknowledgedAlerts.map((alert) => (
                <li
                  key={alert.alertId}
                  className="flex flex-wrap items-center justify-between gap-4 px-5 py-2.5 text-xs text-slate-600"
                >
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 min-w-0 flex-1">
                    <span className="inline-flex items-center gap-1.5 font-medium text-slate-700 shrink-0 w-36">
                      <SeverityIcon level={alert.riskLevel} />
                      <span>{alert.riskLevel}</span>
                      <span aria-hidden="true">·</span>
                      <span className="font-mono-tabular">{alert.patientId}</span>
                    </span>
                    <span className="text-slate-700 flex-1 min-w-[200px]">
                      {alert.reason}
                    </span>
                  </div>
                  <span className="font-mono-tabular text-slate-500 whitespace-nowrap shrink-0">
                    Day {alert.dayNumber} · Ack {acknowledgedMap[alert.alertId]}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
