export const CONFIG = Object.freeze({
  apiBaseUrl: 'https://vehiculo-iot-corona.duckdns.org',
  auxiliaryBaseUrl: '',
  vehicleId: 1,
  maxRecordingMs: 8000,
  maxAudioBytes: 2 * 1024 * 1024,
  maxHistory: 150,
});

export function websocketUrl(vehicleId) {
  const base = CONFIG.apiBaseUrl.replace(/^http/, 'ws').replace(/\/$/, '');
  return `${base}/ws?id_vehiculo=${encodeURIComponent(vehicleId)}`;
}
