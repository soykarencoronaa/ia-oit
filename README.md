# Makasan IA IoT · laboratorio de voz

Aplicación independiente para escuchar una palabra de activación, reconocer una orden en el navegador, obtener una propuesta estructurada con Gemini o Groq, revisarla y confirmarla explícitamente. **Inicia desarmada y sin hardware conectado directamente.** El servicio auxiliar FastAPI interpreta texto; el navegador consulta catálogos, demos y recibe eventos WSS. La IA nunca ejecuta órdenes ni crea rutas.

## Publicación actual

- **Repositorio:** [soykarencoronaa/ia-oit](https://github.com/soykarencoronaa/ia-oit)
- **Sitio en AWS:** [https://ia-oit.duckdns.org](https://ia-oit.duckdns.org)
- **Servidor:** Windows Server con IIS y el servicio auxiliar FastAPI.
- **API IoT usada:** `https://vehiculo-iot-corona.duckdns.org`.

El sitio web, el auxiliar de voz y la API IoT son componentes separados. IIS publica el sitio HTTPS y reenvía las rutas al auxiliar; el auxiliar consulta la API IoT y mantiene sus claves en el servidor. El navegador abre el WSS de la API IoT directamente. Publicar cambios en GitHub no actualiza automáticamente AWS: después de revisar el cambio, copia los archivos correspondientes al servidor y reinicia el servicio auxiliar si cambió el backend.

Este repositorio documenta y contiene el código fuente del proyecto. No incluye credenciales, archivos `.env`, certificados TLS, archivos del sistema IIS ni el contenido de la base de datos. La presencia de la dirección de AWS aquí solo identifica el despliegue esperado; no implica que se haya verificado su disponibilidad desde este entorno.

> Una confirmación en modo API puede enviar una orden a la API real seleccionada. Mantén simulación local durante la revisión. No hay conexión directa con el juguete ni con RDS.

## Estado del contrato de la API

El OpenAPI de `https://vehiculo-iot-corona.duckdns.org` no fue accesible para esta revisión. El archivo local `main.py` confirma provisionalmente: `GET /api/vehiculos`, `GET /api/vehiculos/{id}/comandos`, `GET /api/vehiculos/{id}/demos`, `POST /api/vehiculos/{id}/estado` con `{id_comando, conectado, origen}`, `GET /api/health/rds`, y `WS /ws?id_vehiculo={id}`. El servicio auxiliar intenta el health RDS opcional y conserva “Sin verificar” si no puede confirmarlo. Antes de activar modo API, verifica contratos, auth y eventos con Swagger de la instancia desplegada. No se obtuvo la lista completa verificable de “21 APIs”.

La autenticación REST/WSS debe cotejarse con OpenAPI. El navegador no permite establecer libremente `Authorization` al abrir un WebSocket. Si la API desplegada exige ese encabezado, usa únicamente el mecanismo real ya ofrecido por la API o un proxy autenticado; no se inventa un contrato.

## Arquitectura

```text
Micrófono → reconocimiento de voz del navegador → palabra “excavadora”
          → transcripción del comando → POST /voice/interpret-text
          → Gemini o Groq → propuesta JSON validada contra catálogo real
          → confirmación explícita por voz o botón → REST API (solo armado)
          ← eventos WSS de la API, filtrados por vehículo
```

El reconocimiento continuo usa `SpeechRecognition` / `webkitSpeechRecognition` del navegador. La voz no se manda como archivo a Gemini o Groq en este flujo: el navegador entrega una transcripción y el proveedor clasifica únicamente ese texto. Dependiendo del navegador, su reconocimiento puede usar un servicio de voz remoto; el usuario debe permitir micrófono e internet. La escucha se detiene al ocultar la pestaña o pulsar **Detener escucha**.

## Árbol

```text
ia-iot/
├── frontend/                 # HTML, Bootstrap 5, CSS y módulos ES
│   ├── index.html, favicon.svg
│   ├── css/app.css
│   └── js/                    # config, UI, escucha, API, WSS y confirmación
├── backend/                  # FastAPI auxiliar; no modifica la API IoT
│   ├── app/main.py
│   ├── app/providers/         # Gemini y Groq
│   ├── app/schemas.py
│   ├── tests/
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
└── README.md
```

## Ejecución local

Requiere Python 3.11+. Desde PowerShell:

```powershell
cd .\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edita .env y pega la clave del proveedor elegido.
py -m uvicorn app.main:app --reload --host 127.0.0.1 --port 5501
```

Antes de iniciar, genera una clave para el auxiliar (`python -c "import secrets; print(secrets.token_urlsafe(32))"`) y guárdala en `LAB_ACCESS_TOKEN` dentro de `.env`. Esa clave no es una credencial de la API IoT; protege las rutas privadas del servicio auxiliar. Para usar el panel introdúcela en “Acceso del servicio auxiliar”; se conserva solo en memoria. Abre `http://127.0.0.1:5501/`; Swagger auxiliar: `http://127.0.0.1:5501/docs`. En localhost, el navegador puede pedir permiso de micrófono. La escucha usa el reconocimiento de voz del navegador; la IA auxiliar recibe solo el texto reconocido.

## Proveedores

- **Gemini:** `google-genai`, `models.generate_content` y salida JSON estructurada a partir del texto reconocido.
- **Groq:** `groq`, `chat.completions.create` con salida JSON estructurada a partir del texto reconocido. Configura manualmente un modelo activo en `GROQ_CHAT_MODEL`.

Las claves se crean en Google AI Studio o Groq Console y quedan únicamente en el servidor. Modelos, cuotas, precios y disponibilidad cambian; revisa las consolas oficiales. Un plan gratuito no significa cuota ilimitada ni ausencia permanente de facturación. La tabla actual de Groq publica precio por uso para Whisper y varios modelos de chat; por eso este proyecto no promete que Groq sea gratuito ni activa un modelo de chat automáticamente. Si tu requisito es no pagar, no uses Groq hasta que tu consola confirme expresamente un modelo/cuota sin cobro.

1. Crea/elige un proyecto en [Google AI Studio](https://aistudio.google.com/) o una cuenta en [Groq Console](https://console.groq.com/).
2. Desde la sección de API keys crea una clave y guárdala directamente en `backend/.env` como `GEMINI_API_KEY` o `GROQ_API_KEY`.
3. No pegues la clave en el formulario web, GitHub, capturas ni archivos frontend. Revisa en la consola del proveedor si el modelo seleccionado genera cargos; si hay cuota agotada, espera al reinicio. El código no cambia automáticamente a un modelo de pago.
4. Cambia `AI_PROVIDER=gemini` o `AI_PROVIDER=groq`, reinicia FastAPI y prueba en `/docs`.

## Configuración

`backend/.env.example` contiene proveedor, modelos, claves vacías, host/ID API, timeout, orígenes y límites. `GEMINI_API_KEY`/`GROQ_API_KEY` nunca llegan al navegador. `LAB_ACCESS_TOKEN` protege costos/órdenes del auxiliar y se introduce manualmente en la página, sin guardarse en `localStorage`. `API_BASE_URL`, `API_VEHICLE_ID` y `API_TIMEOUT_SECONDS` configuran consulta de catálogo. No publiques `.env`.

## Endpoint auxiliar y validación

`POST /voice/interpret-text` recibe JSON `{transcripcion, vehicle_id, provider}` y devuelve `{valido, transcripcion, codigo, duracion_ms}`. La propuesta se valida contra comandos activos; se rechazan negación, órdenes múltiples, ambigüedad y códigos desconocidos. La duración es simulada y limitada en servidor. El endpoint solo propone: no ejecuta nada. El endpoint anterior de audio se mantiene en el backend, pero la nueva interfaz ya no lo usa.

También se añadieron al auxiliar `GET /api/vehicles/{id}/demos` y `POST /api/vehicles/{id}/demos/{demo_id}/execute`, que consultan y reenvían las rutas `GET /api/vehiculos/{id}/demos` y `POST /api/vehiculos/{id}/demos/{demo_id}/ejecutar` de la API IoT. Ejecutar la demo requiere el modo armado y confirmación explícita.

No se documenta una tabla fija de frases/códigos porque debe salir del catálogo activo del vehículo. La interfaz debe mostrar los nombres y códigos devueltos por la API.

## Pruebas

```powershell
cd .\backend
py -m pytest
```

Las pruebas unitarias validan esquema y reglas sin llamar a proveedores. Para una prueba funcional manual: abre `/docs`, revisa `/health`, carga el catálogo desde la interfaz y confirma que interpretar una frase en modo local no genere un POST operativo. Solo luego cambia deliberadamente a API, arma y confirma una propuesta vigente; verifica por separado respuesta HTTP y eventos WSS. No se afirma que se haya probado AWS desde aquí.

### Comprobación de WSS en navegador y Postman

1. En Postman abre una solicitud WebSocket a `wss://vehiculo-iot-corona.duckdns.org/ws?id_vehiculo=1` (cambia el ID por el vehículo elegido) y conecta. Si Swagger exige auth, usa exactamente el mecanismo documentado allí.
2. En la página valida el acceso al auxiliar, consulta comandos/demos y pulsa **Conectar WSS**. El token auxiliar no es una credencial de la API IoT; protege el backend de IA y el proxy de escritura. No lo quites sin sustituirlo por autenticación real en el auxiliar.
3. La API IoT debe incluir el origen literal `https://ia-oit.duckdns.org` en su allowlist CORS y en la comprobación de origen del WebSocket. Sin ello el navegador puede mostrar cierre WSS `1006`, aunque Postman conecte. Este permiso se cambia y despliega en la API existente, no en este frontend.
4. Con `ALLOW_API_COMMANDS=false`, confirma que una propuesta no se puede enviar. Esta es la prueba inicial recomendada.
5. Solo después de confirmar contrato, permisos y que ningún puente/hardware pueda actuar, habilita envíos. Una confirmación devuelve primero HTTP; revisa luego si Postman recibe el evento. Eso demuestra aceptación/publicación, no movimiento físico.

## Seguridad y despliegue

- Micrófono fuera de localhost requiere HTTPS; eventos requieren WSS.
- Límites: 8 s, 2 MB, MIME permitido, timeout y máximo 10 interpretaciones/minuto por IP (configurable).
- Pydantic estricto y catálogo allowlist; limitación adicional de tasa y tamaño recomendada en proxy.
- El auxiliar exige `X-Lab-Token` para catálogo, salud upstream, interpretación y escritura. El token auxiliar no reemplaza login/CSRF de la API IoT. `API_BEARER_TOKEN` solo sirve si Swagger confirma Bearer; otros mecanismos de auth requieren adaptar el proxy.
- No persiste audio; claves solo en servidor; `.gitignore`; UI renderiza con `textContent`.
- STOP directo en UI; una orden a la vez; desarme ante fallo, pérdida de WSS o pestaña oculta; sin reenvío automático. En esta versión local STOP es simulación.
- RDS se muestra “Sin verificar”: no se detectó diagnóstico confirmado. No hay conexión MySQL desde navegador.
- En EC2, servir FastAPI tras IIS/Nginx/Caddy con TLS; limitar Uvicorn a loopback y mantener `.env` fuera del contenido público. GitHub Pages solo sirve archivos estáticos, no este backend.

### EC2 e IIS (Windows Server)

La API Vehículos IoT existente conserva su propio backend, servicio y RDS. Esta app agrega un **servicio auxiliar FastAPI separado** para voz, secretos de IA y proxy REST; no sustituye ni se copia encima del backend IoT. En IIS se publica un único sitio HTTPS que hace proxy al auxiliar, y el auxiliar sirve el frontend.

1. Crea un directorio de aplicación privado, por ejemplo `C:\apps\makasan-ia-iot`. Copia ahí el contenido de `ia-iot/`: `frontend/`, `backend/app/` y `backend/requirements.txt`. Mantén `frontend/index.html`, `frontend/css`, `frontend/js` y `frontend/favicon.svg` juntos. No muevas solamente `index.html` a una carpeta pública distinta: las rutas `/css`, `/js` y `/favicon.svg` las sirve FastAPI desde `frontend/`.
2. **No copies el workspace completo, CONTROL, `cv-lab`, `sensorial-iot`, firmware ni el proyecto de API anterior.** No subas `.venv/`, `__pycache__/` ni archivos `.env` a la raíz pública de IIS. Crea `C:\apps\makasan-ia-iot\backend\.env` manualmente, fuera de cualquier `wwwroot`, con claves propias del servidor.
3. Instala Python 3.11+ y los requisitos en un entorno virtual dentro del directorio privado. Configura `API_BASE_URL=https://vehiculo-iot-corona.duckdns.org`, proveedor/clave, `LAB_ACCESS_TOKEN` y límites. Mantén `ALLOW_API_COMMANDS=false` durante la instalación y la prueba de interfaz.
4. Inicia Uvicorn como servicio de Windows enlazado a `127.0.0.1:8010`, con directorio de trabajo `C:\apps\makasan-ia-iot\backend`. No abras el puerto 8010 en el firewall/SG.
5. En IIS instala ARR y URL Rewrite y configura el sitio HTTPS (con certificado) como proxy inverso de **todas las rutas** hacia `http://127.0.0.1:8010`. El proxy debe conservar `/`, `/voice/interpret-text`, `/api/...`, `/js/...`, `/css/...` y `/favicon.svg`. El navegador se conecta directamente a WSS de la API IoT en su dominio. Expón públicamente solo 80/443.
6. `ALLOWED_ORIGINS` corresponde al origen que llama al **backend auxiliar**; al servir frontend y auxiliar en el mismo host, usa el dominio HTTPS exacto del nuevo sitio. Por separado, la API IoT debe permitir ese dominio en su allowlist de origen WSS. La app nueva no modifica dicha allowlist.
7. No necesitas que `wwwroot` contenga las carpetas de frontend si IIS hace proxy a Uvicorn. Si eliges servir `frontend/` como estático desde IIS, debes crear excepciones de proxy para archivos y reenviar `/voice`/`api` al servicio; el método de host único a Uvicorn es más simple.
8. Para GitHub Pages solo se pueden publicar archivos estáticos; el auxiliar y las claves deben seguir alojados en EC2. Además, la API requiere permitir el origen exacto de Pages para WSS. No publiques `.env` ni secretos.

## Qué sucede al confirmar un movimiento

La página consulta el catálogo al auxiliar; este consulta `GET /api/vehiculos/{id}/comandos` en Vehículos IoT. Tras la interpretación, la confirmación manual manda al auxiliar `POST /api/vehicles/{id}/state`; el auxiliar reenvía al servidor IoT `POST /api/vehiculos/{id}/estado` con el `id_comando` real, `conectado` y `origen`. La ruta local inspeccionada registra historial y publica por WSS un evento `estado_vehiculo/actualizar`. La página y Postman deben conectarse a `wss://vehiculo-iot-corona.duckdns.org/ws?id_vehiculo={id}` para recibir ese evento.

El navegador **no puede hacer que Postman muestre una solicitud HTTP enviada desde otra página**. La petición POST se comprueba en DevTools → Red (o logs del servidor); Postman conectado por WSS muestra el evento que publica la API. Esta distinción es normal.

`ALLOW_API_COMMANDS=false` bloquea el POST operativo. Para probar solo el flujo de interpretación, déjalo así. Para confirmar una orden contra la API, actívalo en el `.env` privado del auxiliar y reinicia el servicio, después de cotejar el contrato remoto y confirmar que ningún puente ESP/vehículo pueda actuar. El endpoint `/estado` es operativo; aunque esta app no conecte hardware directamente, la API puede distribuir el evento a un puente ya conectado. Si se exige una prueba estrictamente sin hardware, debe existir y verificarse en Swagger un endpoint de simulación/evento sin efecto operativo; no se debe usar `/estado` para simularlo.

La API local observada indica body `{id_comando, conectado, origen}` y host `vehiculo-iot-corona.duckdns.org`. El OpenAPI de AWS no se pudo recuperar aquí; valida body, autenticación, estado HTTP, WSS y orígenes antes de habilitar el interruptor. Si Swagger desplegado difiere, el proxy se debe adaptar primero.

La interfaz distingue **transcripción → propuesta → confirmación → HTTP aceptado → evento WSS**. La tabla de gestos se alimenta del catálogo; no se inventan códigos. No se conecta hardware. Más adelante los módulos de audio podrán integrarse en CONTROL conservando su autenticación/CSRF y sin duplicar permisos.
