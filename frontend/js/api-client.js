let labToken = '';
export function setLabToken(value) { labToken = value.trim(); }

export class ApiClient {
  constructor() { this.base = ''; }
  async request(path, { method = 'GET', body, timeoutMs = 9000 } = {}) {
    const controller = new AbortController(); const started = performance.now();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const headers = body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' };
      if (labToken) headers['X-Lab-Token'] = labToken;
      const response = await fetch(`${this.base}${path}`, {
        method, signal: controller.signal, credentials: 'omit',
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const raw = await response.text(); let data = null;
      try { data = raw ? JSON.parse(raw) : null; } catch { data = { detail: raw.slice(0, 300) }; }
      if (!response.ok) throw new Error(`HTTP ${response.status}: ${data?.detail ?? response.statusText}`);
      return { data, latencyMs: Math.round(performance.now() - started), status: response.status };
    } finally { clearTimeout(timer); }
  }
  vehicles() { return this.request('/api/vehicles'); }
  commands(vehicleId) { return this.request(`/api/vehicles/${vehicleId}/commands`); }
  demos(vehicleId) { return this.request(`/api/vehicles/${vehicleId}/demos`); }
  upstreamHealth() { return this.request('/api/upstream-health'); }
  async commandStatus() { const headers = labToken ? { 'X-Lab-Token': labToken } : {}; const response = await fetch('/api/command-status', { headers, credentials: 'same-origin' }); if (!response.ok) throw new Error(`Auxiliar HTTP ${response.status}`); return response.json(); }
  sendState(vehicleId, commandId, origin = 'IA_VOICE_CONFIRMED', connected = true) {
    return this.request(`/api/vehicles/${vehicleId}/state`, { method: 'POST', body: { id_comando: commandId, conectado: connected, origen: origin } });
  }
  executeDemo(vehicleId, demoId) {
    return this.request(`/api/vehicles/${vehicleId}/demos/${demoId}/execute`, { method: 'POST', timeoutMs: 180000 });
  }
}

export async function interpretTranscript({ transcript, vehicleId, provider }) {
  const controller = new AbortController(); const timer = setTimeout(() => controller.abort(), 30000);
  try {
    const headers = labToken ? { 'X-Lab-Token': labToken } : {};
    headers['Content-Type'] = 'application/json';
    const response = await fetch('/voice/interpret-text', { method: 'POST', body: JSON.stringify({ transcripcion: transcript, vehicle_id: Number(vehicleId), provider }), headers, signal: controller.signal, credentials: 'same-origin' });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(`HTTP ${response.status}: ${data.detail ?? 'Error del servicio auxiliar'}`);
    return data;
  } finally { clearTimeout(timer); }
}
