import { websocketUrl } from './config.js';
import { ui } from './ui.js';

export class WsClient {
  constructor() { this.socket = null; this.manual = false; this.retry = 0; this.retryTimer = null; }
  connect(vehicleId) {
    this.close(false); this.manual = false;
    const socket = this.socket = new WebSocket(websocketUrl(vehicleId));
    ui.setText('wsStatus', 'WSS · Conectando');
    socket.addEventListener('open', () => { if (socket !== this.socket) return; this.retry = 0; ui.setText('wsStatus', 'WSS · En línea'); ui.log('WSS', 'conectado', { vehicleId }); });
    socket.addEventListener('message', (event) => {
      if (socket !== this.socket) return;
      try { const data = JSON.parse(event.data); const eventId = Number(data?.datos?.id_vehiculo ?? data?.id_vehiculo ?? vehicleId); if (eventId !== Number(vehicleId)) return; ui.setText('lastEvent', JSON.stringify(data)); ui.log('Evento WSS', data.tipo ?? 'mensaje', data); }
      catch { ui.log('WSS', 'mensaje no JSON descartado'); }
    });
    socket.addEventListener('error', () => { ui.setText('wsStatus', 'WSS · Error'); ui.log('WSS', 'error de conexión; revisa origen, TLS y handshake en API'); });
    socket.addEventListener('close', (event) => {
      if (socket !== this.socket) return; ui.setText('wsStatus', `WSS · Cerrado ${event.code}`); ui.log('WSS', 'desconectado', { code: event.code, reason: event.reason });
      window.__armed = false; ui.setText('modeBadge', 'DESARMADO · WSS CERRADO');
      if (!this.manual && this.retry < 2) { const delay = 1500 * (this.retry + 1); this.retry += 1; this.retryTimer = setTimeout(() => this.connect(vehicleId), delay); }
    });
  }
  close(manual = true) { this.manual = manual; clearTimeout(this.retryTimer); this.retryTimer = null; if (this.socket) { const old = this.socket; this.socket = null; if (old.readyState < WebSocket.CLOSING) old.close(1000, 'Cierre solicitado'); } }
}
