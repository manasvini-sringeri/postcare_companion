  extractDischargeSummary: async (file: File): Promise<string> => {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${BASE}/api/discharge-summary/extract`, {
      method: 'POST',
      body: form, // no Content-Type header: the browser sets it
    });
    if (!res.ok) {
      const err = await res.json().catch(() => null);
      throw new Error(err?.detail ?? 'PDF upload failed');
    }
    return (await res.json()).text as string;
  },