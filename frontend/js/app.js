import { CONFIG } from './config.js';
import { ui } from './ui.js';
import { ApiClient, setLabToken, interpretTranscript } from './api-client.js';
import { WsClient } from './ws-client.js';
import { confirmProposal, sendStop } from './command-controller.js';

const api = new ApiClient();
const ws = new WsClient();
window.__armed = false;
window.__commands = [];
window.__demos = [];
document.getElementById('vehicleId').value = CONFIG.vehicleId;

let recognition = null;
let listening = false;
let awaitingCommand = false;
let wakeTimer = null;
let interpreting = false;

function normalize(text) {
  return String(text ?? '').toLocaleLowerCase('es-MX').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim();
}

function disarm(message = 'Control desarmado.') {
  window.__armed = false;
  ui.setText('modeBadge', 'SIMULACIÓN · DESARMADO');
  document.getElementById('armBtn').textContent = 'Armar control API';
  if (message) ui.setNotice(message);
}

async function loadVehicleData() {
  const vehicleId = ui.vehicleId;
  try {
    ui.setText('apiStatus', 'API · Consultando');
    const [commands, demos] = await Promise.all([api.commands(vehicleId), api.demos(vehicleId)]);
    window.__commands = (commands.data ?? []).filter((row) => row.activo === true || String(row.activo) === '1');
    window.__demos = (demos.data ?? []).filter((row) => row.activo === true || String(row.activo) === '1');
    ui.setCatalog(window.__commands);
    ui.setDemos(window.__demos);
    ui.setText('vehicleState', `ID ${vehicleId}`);
    ui.setText('apiStatus', 'API · Catálogo recibido');
    ui.setText('latencyState', `${Math.max(commands.latencyMs, demos.latencyMs)} ms`);
    ui.log('REST GET', 'catálogo y demos recibidos', { vehicleId, comandos: window.__commands.length, demos: window.__demos.length });
    return true;
  } catch (error) {
    window.__commands = []; window.__demos = [];
    ui.setCatalog([]); ui.setDemos([]);
    ui.setText('apiStatus', 'API · Error de acceso');
    ui.setNotice(`${error.message}. Comprueba acceso al auxiliar y API_BASE_URL en backend/.env.`, 'error');
    ui.log('REST GET error', error.message, { vehicleId });
    return false;
  }
}

async function interpretCommand(text) {
  if (interpreting) return;
  if (!window.__commands.length) {
    ui.setNotice('Primero valida el acceso y actualiza el catálogo de comandos.', 'error');
    return;
  }
  interpreting = true;
  ui.setText('aiStatus', `IA · ${ui.provider} interpretando`);
  ui.setText('transcript', text);
  ui.setNotice('La IA está comparando la orden reconocida con el catálogo activo. Aún no se envía ningún movimiento.');
  ui.log('Voz reconocida', text);
  try {
    const proposal = await interpretTranscript({ transcript: text, vehicleId: ui.vehicleId, provider: ui.provider });
    ui.showProposal(proposal, window.__commands.find((row) => Number(row.codigo) === Number(proposal.codigo)));
    ui.setText('aiStatus', `IA · ${ui.provider} lista`);
    ui.setNotice(proposal.valido ? 'Propuesta lista. Di “confirmar” para enviarla o “cancelar”.' : 'La orden no coincidió con un único movimiento activo; no se envió.', proposal.valido ? 'warning' : 'error');
  } catch (error) {
    ui.setText('aiStatus', /429/.test(error.message) ? 'IA · Cuota limitada' : 'IA · Error');
    ui.setNotice(error.message, 'error'); ui.log('Interpretación fallida', error.message);
  } finally { interpreting = false; }
}

function processCommandIntent(text) {
  const normalized = normalize(text);
  if (/\b(demo|demostracion|demostración)\b/.test(normalized)) {
    const demo = window.__demos.find((row) => Number(row.id_demo) === Number(document.getElementById('demoSelect').value));
    if (!demo) { ui.setNotice('Selecciona y carga una demo activa antes de pedir que la ejecute.', 'error'); return; }
    ui.showDemoProposal(demo);
    ui.setNotice(`Demo “${demo.nombre ?? demo.id_demo}” preparada. Di “confirmar” o “cancelar”.`, 'warning');
    return;
  }
  void interpretCommand(text);
}

async function handleRecognized(text) {
  const normalized = normalize(text);
  if (!normalized) return;
  ui.setText('transcript', text);
  ui.log('Reconocimiento navegador', text);

  if (window.__currentProposal) {
    if (/\b(cancelar|cancela|no confirmar|descartar)\b/.test(normalized)) {
      ui.clearProposal(); ui.setNotice('Propuesta cancelada por voz; no se envió.'); ui.log('Propuesta', 'cancelada por voz'); return;
    }
    if (/\b(confirmar|confirmo|ejecutar|ejecuta|si|sí)\b/.test(normalized)) {
      try {
        await confirmProposal(api);
        ui.setNotice('Solicitud aceptada por HTTP. Revisa por separado el evento WSS.');
      } catch (error) {
        disarm('Fallo al confirmar; control desarmado.'); ui.setNotice(error.message, 'error'); ui.log('Confirmación fallida', error.message);
      }
      return;
    }
  }

  // DETENER solo se ejecuta directamente cuando está armado y el catálogo valida el código 9.
  if (/\b(detener|alto|parar)\b/.test(normalized) && window.__armed) {
    try { await sendStop(api); ui.setNotice('Orden DETENER enviada directamente.'); }
    catch (error) { ui.setNotice(error.message, 'error'); ui.log('STOP fallido', error.message); }
    return;
  }

  const wake = normalized.indexOf('excavadora');
  if (wake >= 0) {
    const commandText = normalized.slice(wake + 'excavadora'.length).trim();
    if (commandText) {
      awaitingCommand = false; clearTimeout(wakeTimer);
      processCommandIntent(commandText);
    } else {
      awaitingCommand = true;
      clearTimeout(wakeTimer);
      wakeTimer = setTimeout(() => { awaitingCommand = false; ui.setText('wakeState', listening ? 'Escuchando palabra de activación' : 'Asistente detenido'); }, 9000);
      ui.setText('wakeState', 'Palabra detectada · di una orden');
      ui.setNotice('Te escucho. Di una sola orden, por ejemplo “avanza”.');
    }
    return;
  }
  if (awaitingCommand) {
    awaitingCommand = false; clearTimeout(wakeTimer);
    if (/^(cancelar|cancela|olvidalo|olvidalo)$/.test(normalized)) { ui.setNotice('Escucha de orden cancelada.'); return; }
    processCommandIntent(normalized);
  }
}

function stopListening() {
  listening = false; awaitingCommand = false; clearTimeout(wakeTimer);
  if (recognition) { recognition.onend = null; try { recognition.stop(); } catch {} }
  recognition = null;
  document.getElementById('listenBtn').disabled = false;
  document.getElementById('stopListenBtn').disabled = true;
  ui.setText('micState', 'Micrófono apagado'); ui.setText('wakeState', 'Asistente detenido');
  disarm('Asistente detenido y control desarmado.');
  ui.log('Voz', 'escucha detenida');
}

function startListening() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    ui.setNotice('Este navegador no ofrece reconocimiento de voz continuo. Prueba Edge o Chrome actualizado por HTTPS.', 'error');
    ui.log('Voz', 'SpeechRecognition no disponible'); return;
  }
  if (listening) return;
  listening = true;
  const startRecognition = () => {
    if (!listening || document.hidden) return;
    const instance = new Recognition();
    recognition = instance;
    instance.lang = 'es-MX'; instance.continuous = true; instance.interimResults = false; instance.maxAlternatives = 1;
    instance.onstart = () => { ui.setText('micState', 'Escucha activa'); ui.setText('wakeState', awaitingCommand ? 'Esperando una orden' : 'Escuchando “excavadora”'); };
    instance.onresult = (event) => {
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index];
        if (result.isFinal) void handleRecognized(result[0]?.transcript ?? '');
      }
    };
    instance.onerror = (event) => {
      ui.log('Reconocimiento error', event.error);
      if (['not-allowed', 'service-not-allowed', 'audio-capture'].includes(event.error)) {
        listening = false; document.getElementById('listenBtn').disabled = false; document.getElementById('stopListenBtn').disabled = true;
        ui.setText('micState', 'Micrófono sin permiso'); ui.setText('wakeState', 'Asistente detenido');
        ui.setNotice(`El navegador no pudo usar el micrófono (${event.error}). Revisa permisos del sitio.`, 'error');
      }
    };
    instance.onend = () => {
      if (recognition !== instance) return;
      recognition = null;
      if (listening && !document.hidden) setTimeout(startRecognition, 350);
    };
    try { instance.start(); }
    catch (error) { ui.log('Reconocimiento no inició', error.message); if (listening) setTimeout(startRecognition, 700); }
  };
  document.getElementById('listenBtn').disabled = true; document.getElementById('stopListenBtn').disabled = false;
  ui.setText('micState', 'Solicitando micrófono'); ui.setText('wakeState', 'Iniciando escucha');
  ui.setNotice('El navegador está iniciando reconocimiento de voz. Di “excavadora” para comenzar una orden.');
  startRecognition();
}

document.getElementById('applyLabTokenBtn').addEventListener('click', async () => {
  const input = document.getElementById('labToken'); setLabToken(input.value); input.value = '';
  try {
    const [{ data: health }, { data: vehicles }] = await Promise.all([api.upstreamHealth(), api.vehicles()]);
    ui.setText('apiStatus', `API · ${health.status}`); ui.setText('rdsStatus', `RDS · ${health.rds}`);
    ui.setVehicles(vehicles); ui.setNotice('Acceso al servicio auxiliar validado. La clave se descartó del campo y permanece solo en memoria.');
    ui.log('Auxiliar', 'acceso validado', { vehicles: vehicles.length }); await loadVehicleData();
  } catch (error) { ui.setText('apiStatus', 'API · Acceso pendiente'); ui.setNotice(error.message, 'error'); ui.log('Acceso auxiliar', error.message); }
});

document.getElementById('loadCatalogBtn').addEventListener('click', () => { void loadVehicleData(); });
document.getElementById('connectWsBtn').addEventListener('click', () => ws.connect(ui.vehicleId));
document.getElementById('listenBtn').addEventListener('click', startListening);
document.getElementById('stopListenBtn').addEventListener('click', stopListening);
document.getElementById('armBtn').addEventListener('click', async () => {
  if (window.__armed) { disarm('Control desarmado manualmente.'); return; }
  if (!window.__commands.length) { ui.setNotice('Valida el acceso y consulta el catálogo antes de armar.', 'error'); return; }
  if (ws.socket?.readyState !== WebSocket.OPEN) { ui.setNotice('Conecta el WSS antes de armar el modo API.', 'error'); return; }
  try {
    const status = await api.commandStatus();
    if (!status.enabled) { ui.setNotice('El servidor mantiene ALLOW_API_COMMANDS=false; no se enviarán órdenes.', 'error'); return; }
    window.__armed = true; ui.setText('modeBadge', 'MODO API · ARMADO'); document.getElementById('armBtn').textContent = 'Desarmar control';
    ui.setNotice('Control armado. Cada movimiento o demo todavía exige confirmación explícita.'); ui.log('Control', 'armado manualmente');
  } catch (error) { ui.setNotice(error.message, 'error'); }
});
document.getElementById('prepareDemoBtn').addEventListener('click', () => {
  const demo = window.__demos.find((row) => Number(row.id_demo) === Number(document.getElementById('demoSelect').value));
  if (!demo) { ui.setNotice('Selecciona una demo activa primero.', 'error'); return; }
  ui.showDemoProposal(demo); ui.setNotice(`Demo “${demo.nombre ?? demo.id_demo}” preparada. Di “confirmar” o pulsa el botón para enviarla.` , 'warning');
});
document.getElementById('vehicleId').addEventListener('change', () => {
  disarm('Vehículo cambiado; control desarmado.'); window.__commands = []; window.__demos = [];
  ui.setCatalog([]); ui.setDemos([]); ui.clearProposal(); ui.setText('vehicleState', `ID ${ui.vehicleId}`); ws.close(); void loadVehicleData();
});
document.getElementById('confirmBtn').addEventListener('click', async () => {
  try { await confirmProposal(api); ui.setNotice('Solicitud aceptada por HTTP. Revisa el evento WSS por separado.'); }
  catch (error) { disarm('Falló la confirmación; control desarmado.'); ui.setNotice(error.message, 'error'); ui.log('Confirmación fallida', error.message); }
});
document.getElementById('cancelBtn').addEventListener('click', () => { ui.clearProposal(); ui.setNotice('Propuesta descartada; no se envió.'); ui.log('Propuesta', 'cancelada por usuario'); });
document.getElementById('stopBtn').addEventListener('click', async () => { try { await sendStop(api); } catch (error) { ui.setNotice(error.message, 'error'); ui.log('STOP fallido', error.message); } });
document.getElementById('clearLogBtn').addEventListener('click', () => document.getElementById('eventLog').replaceChildren());

document.addEventListener('visibilitychange', () => { if (document.hidden) { stopListening(); ws.close(); ui.log('Seguridad', 'pestaña oculta: escucha detenida, control desarmado y WSS cerrado'); } });
window.addEventListener('beforeunload', () => { listening = false; ws.close(); if (recognition) { try { recognition.stop(); } catch {} } });
ui.log('Inicio', 'aplicación desarmada; escucha continua apagada; API no se invoca hasta validar acceso.');
void api.upstreamHealth().then(({ data }) => {
  ui.setText('apiStatus', `API · ${data.status}`); ui.setText('rdsStatus', `RDS · ${data.rds}`);
  ui.log('API auxiliar', 'el proxy responde; valida el acceso para cargar vehículos y catálogo');
}).catch((error) => {
  ui.setText('apiStatus', 'API · Acceso pendiente'); ui.log('API auxiliar', error.message);
});
