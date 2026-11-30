
const BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

export const api = {
  extractDischargeSummary: async (file: File): Promise<string> => {
    const form = new FormData();
    form.append('file', file);

    const res = await fetch(`${BASE}/api/discharge-summary/extract`, {
      method: 'POST',
      body: form,
    });

    if (!res.ok) {
      const err = await res.json().catch(() => null);
      throw new Error(err?.detail ?? 'PDF upload failed');
    }

    const data = await res.json();
    return data.text as string;
  },

  getPatientCheckins: async (patientId: string) => {
    const res = await fetch(
      `${BASE}/api/patients/${encodeURIComponent(patientId)}/checkins`
    );

    if (!res.ok) {
      const err = await res.json().catch(() => null);
      throw new Error(err?.detail ?? 'Failed to fetch patient check-ins');
    }

    return await res.json();
  },

  getDbPatients: async () => {
    const res = await fetch(`${BASE}/api/db/patients`);

    if (!res.ok) {
      throw new Error('Failed to fetch database patients');
    }

    return await res.json();
  },
};
