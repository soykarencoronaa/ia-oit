const byId = (id) => document.getElementById(id);

export const ui = {
  get vehicleId() { return Math.max(1, Number(byId('vehicleId').value) || 1); },
  get provider() { return byId('provider').value; },
  setText(id, value) { const el = byId(id); if ('value' in el && (el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement)) el.value = String(value ?? ''); else el.textContent = String(value ?? ''); },
  setNotice(message, kind = 'info') { const el = byId('notice'); el.textContent = message; el.dataset.kind = kind; },
  log(type, message, data = null) {
    const row = document.createElement('div'); row.className = 'log-row';
    const time = document.createElement('time'); time.textContent = new Date().toLocaleTimeString();
    const body = document.createElement('span'); body.textContent = `${type}: ${message}${data ? ` · ${JSON.stringify(data)}` : ''}`;
    row.append(time, body); const log = byId('eventLog'); log.prepend(row);
    while (log.children.length > 150) log.lastElementChild.remove();
  },
  setCatalog(commands) {
    const select = byId('commandSelect'); select.replaceChildren();
    const placeholder = new Option(commands.length ? 'Selecciona un comando' : 'No hay comandos activos', ''); select.add(placeholder);
    const rows = byId('catalogRows'); rows.replaceChildren();
    if (!commands.length) { const tr = document.createElement('tr'); const td = document.createElement('td'); td.colSpan = 3; td.textContent = 'No hay comandos activos.'; tr.append(td); rows.append(tr); }
    for (const cmd of commands) {
      const name = String(cmd.nombre ?? cmd.descripcion ?? 'Comando sin nombre');
      const code = Number(cmd.codigo); select.add(new Option(`${name} · código ${code}`, String(code)));
      const tr = document.createElement('tr');
      for (const value of [name, Number.isFinite(code) ? code : '—', 'Sí']) { const td = document.createElement('td'); td.textContent = String(value); tr.append(td); }
      rows.append(tr);
    }
  },
  setVehicles(vehicles) {
    const select = byId('vehicleId'); const previous = select.value;
    select.replaceChildren();
    for (const vehicle of vehicles) {
      const id = Number(vehicle.id_vehiculo); if (!Number.isInteger(id) || id < 1) continue;
      select.add(new Option(`${vehicle.nombre ?? `Vehículo ${id}`} · ID ${id}`, String(id)));
    }
    if (!select.options.length) select.add(new Option('Sin vehículos disponibles', '1'));
    if ([...select.options].some((option) => option.value === previous)) select.value = previous;
  },
  setDemos(demos) {
    const select = byId('demoSelect'); const previous = select.value;
    select.replaceChildren(new Option(demos.length ? 'Selecciona una demo activa' : 'Sin demos activas', ''));
    for (const demo of demos) {
      const id = Number(demo.id_demo); if (!Number.isInteger(id) || id < 1) continue;
      select.add(new Option(`${demo.nombre ?? `Demo ${id}`} · ID ${id}`, String(id)));
    }
    if ([...select.options].some((option) => option.value === previous)) select.value = previous;
  },
  showProposal(proposal, command) {
    window.__currentProposal = proposal;
    this.setText('transcript', proposal.transcripcion);
    this.setText('proposalTitle', proposal.valido ? (command?.nombre ?? `Comando ${proposal.codigo}`) : 'No se pudo validar una orden única');
    this.setText('proposalCode', proposal.valido ? `Código ${proposal.codigo}` : 'INVÁLIDA');
    this.setText('proposalDetails', proposal.valido ? `Duración simulada: ${proposal.duracion_ms} ms. Aún no se ha enviado.` : 'Repite una sola orden afirmativa, breve y clara.');
    document.getElementById('confirmBtn').disabled = !proposal.valido;
    document.getElementById('cancelBtn').disabled = false;
    this.log('Propuesta IA', proposal.valido ? 'pendiente de confirmación' : 'rechazada', proposal);
  },
  showDemoProposal(demo) {
    const proposal = { kind: 'demo', id_demo: Number(demo.id_demo), valido: true };
    window.__currentProposal = proposal;
    this.setText('proposalTitle', `Demo: ${demo.nombre ?? `ID ${demo.id_demo}`}`);
    this.setText('proposalCode', `Demo ${demo.id_demo}`);
    this.setText('proposalDetails', 'La ejecución envía una petición POST a la API y puede emitir movimientos por WSS. Aún no se ha enviado.');
    byId('confirmBtn').disabled = false; byId('cancelBtn').disabled = false;
    this.log('Propuesta demo', 'pendiente de confirmación', { id_demo: demo.id_demo, nombre: demo.nombre });
  },
  clearProposal() {
    window.__currentProposal = null;
    this.setText('proposalTitle', 'Sin propuesta vigente'); this.setText('proposalCode', '—');
    this.setText('proposalDetails', 'Di “excavadora” y una sola orden clara para preparar una propuesta.');
    document.getElementById('confirmBtn').disabled = true; document.getElementById('cancelBtn').disabled = true;
  },
  setTab(name) {
    document.querySelectorAll('.tabs [data-tab]').forEach((button) => button.classList.toggle('active', button.dataset.tab === name));
    document.querySelectorAll('.tab-panel').forEach((panel) => panel.classList.toggle('active', panel.id === `tab-${name}`));
  },
};

document.querySelectorAll('.tabs [data-tab]').forEach((button) => button.addEventListener('click', () => ui.setTab(button.dataset.tab)));
