import { AlertTriangle } from 'lucide-react';
import { DISCLAIMER_TEXT } from '../services/mockPatientRepository';

interface DisclaimerBannerProps {
  position: 'top' | 'bottom';
}

export function DisclaimerBanner({ position }: DisclaimerBannerProps) {
  return (
    <div
      role="alert"
      aria-label={`Research prototype clinical disclaimer (${position})`}
      className="w-full rounded-lg border border-amber-400 bg-amber-50 px-4 py-3 text-amber-950"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-700"
          aria-hidden="true"
        />
        <p className="text-sm font-medium leading-snug">{DISCLAIMER_TEXT}</p>
      </div>
    </div>
  );
}
