import { ui } from './ui.js';

export async function confirmProposal(api) {
  const proposal = window.__currentProposal;
  if (!proposal || (proposal.kind !== 'demo' && !proposal.valido)) throw new Error('No hay una propuesta vigente para confirmar.');
  if (!window.__armed) throw new Error('El control está desarmado.');
  if (proposal.kind === 'demo') {
    const demo = window.__demos?.find((item) => Number(item.id_demo) === Number(proposal.id_demo) && (item.activo === true || String(item.activo) === '1'));
    if (!demo) throw new Error('La demo dejó de estar activa; actualiza la lista antes de ejecutarla.');
    const result = await api.executeDemo(ui.vehicleId, Number(demo.id_demo));
    ui.setText('httpState', `Demo HTTP ${result.data.http_status} aceptada`); ui.setText('latencyState', `${result.latencyMs} ms`);
    ui.log('HTTP aceptado', 'demo confirmada por usuario', result.data.data); ui.clearProposal();
    return result;
  }
  const command = window.__commands.find((item) => Number(item.codigo) === Number(proposal.codigo));
  if (!command || !(command.activo === true || String(command.activo) === '1')) throw new Error('El comando dejó de estar activo en el catálogo. Vuelve a consultarlo.');
  const result = await api.sendState(ui.vehicleId, Number(command.id_comando));
  ui.setText('httpState', `HTTP ${result.data.http_status} aceptado`); ui.setText('latencyState', `${result.latencyMs} ms`);
  ui.log('HTTP aceptado', 'orden confirmada por usuario', result.data.data); ui.clearProposal();
  return result;
}

export async function sendStop(api) {
  if (!window.__armed) { ui.setNotice('DETENER en modo local: simulación, no se envió a la API.'); ui.log('STOP', 'simulación local'); return; }
  const stop = window.__commands?.find((item) => Number(item.codigo) === 9 && (item.activo === true || String(item.activo) === '1'));
  if (!stop) throw new Error('El catálogo no confirma un comando DETENER activo con código 9; no se envió nada.');
  const result = await api.sendState(ui.vehicleId, Number(stop.id_comando), 'IA_VOICE_STOP', false);
  ui.setText('httpState', `STOP HTTP ${result.data.http_status}`); ui.setText('latencyState', `${result.latencyMs} ms`); ui.log('STOP HTTP', 'enviado directamente, sin IA', result.data.data);
}
