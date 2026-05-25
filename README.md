# NexTech Store — Agente Inteligente de E-Commerce

Proyecto de grado — UNIVALLE 2026.
Sistema de agente IA con memoria persistente para comercio electronico boliviano.

---

## Inicio rapido

```
docker compose up -d
venv_linux/bin/uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```
Frontend: abrir http://localhost:3000 (con `python -m http.server 3000` desde `/frontend`)

---

## Arquitectura del sistema

```
Usuario (navegador)
    |
    | HTTP / SSE
    v
FastAPI  backend/main.py  puerto 8000
    |
    +---> Auth          backend/auth/auth_handler.py
    |
    +---> AgentOrchestrator   backend/agent/orchestrator.py
    |         |
    |         +---> LangChain ReAct Agent
    |         |         modelo: claude-sonnet-4-6 (Anthropic)
    |         |         tools:  backend/agent/tools.py
    |         |         prompt: backend/agent/prompts.py
    |         |
    |         +---> Redis (sesion activa)
    |         |         backend/memory/redis_manager.py
    |         |
    |         +---> PostgreSQL (memoria persistente)
    |                   backend/memory/pg_memory.py
    |
    +---> EmailService   backend/services/email_service.py
    |
    +---> ValidadorTransaccional   backend/middleware/validator.py
```

---

## Donde esta configurado cada componente

### Modelo Claude / LangChain
**Archivo:** `backend/agent/orchestrator.py`
```python
self.llm = ChatAnthropic(model="claude-sonnet-4-6", max_tokens=800)
self.agent = create_react_agent(self.llm, self.tools, prompt=SystemMessage(...))
```
- El orquestador recibe cada mensaje del usuario
- Construye el historial de mensajes (HumanMessage / AIMessage)
- Llama a `agent.astream()` y hace streaming SSE chunk por chunk al frontend
- Al terminar guarda el intercambio en PostgreSQL y actualiza Redis

### Personalidad y reglas del agente (Nexo)
**Archivo:** `backend/agent/prompts.py`
- Define quien es Nexo, su idioma (boliviano informal) y sus reglas
- Flujo de compra paso a paso
- Flujo de recompra automatica
- Flujo de historial de compras
- El orquestador inyecta dinamicamente nombre, CI y correo del cliente autenticado

### Herramientas del agente (lo que Claude puede hacer)
**Archivo:** `backend/agent/tools.py`

| Tool | Accion |
|---|---|
| `consultar_inventario` | SELECT ILIKE en nombre y categoria |
| `verificar_stock` | SELECT por id_producto |
| `registrar_preorden` | INSERT pedido + detalles + UPDATE stock |
| `recuperar_ultima_compra` | JOIN pedidos mas reciente del cliente |
| `recuperar_historial_compras` | Todos los pedidos del cliente con detalle |

### Redis — sesiones activas
**Archivo:** `backend/memory/redis_manager.py`
**Variable de entorno:** `REDIS_URL`, `SESSION_TTL_SECONDS`

Dos claves por sesion (TTL 2 horas):
- `ctx:{session_id}` — historial de mensajes de la sesion actual
- `client:{session_id}` — datos del cliente autenticado (nombre, CI, correo)

Si Redis falla, el sistema sigue funcionando con PostgreSQL como fallback.

### PostgreSQL — memoria persistente
**Archivo:** `backend/memory/pg_memory.py`
**Variable de entorno:** `DATABASE_URL`

Funciones principales:
- `save_message` / `load_history` — historial en `historial_memoria_chat`
- `get_or_create_session` — crea sesion en `sesiones_chat`
- `get_last_order` — ultimo pedido para bienvenida y recompra
- `get_all_orders` — historial completo para cuando el usuario lo pide

### Esquema de base de datos
**Archivo:** `backend/db/schema.sql`
**ORM:** `backend/db/models.py`
**Motor:** `backend/db/database.py` (SQLAlchemy async + asyncpg)

```
usuarios_clientes     — registro con PIN SHA-256
sesiones_chat         — sesiones vinculadas al cliente
historial_memoria_chat — cada mensaje guardado
inventario_productos  — catalogo con stock (se descuenta al comprar)
pedidos_preorden      — cabecera del pedido
detalles_preorden     — lineas del pedido con precio historico
```

La funcion `init_db()` crea todas las tablas y siembra 15 productos
automaticamente al primer arranque.

### Autenticacion
**Archivo:** `backend/auth/auth_handler.py`
- PIN de 4 digitos hasheado con SHA-256 (`hashlib`, sin dependencias externas)
- `register_user` — verifica correo unico, crea usuario
- `login_user` — compara hash, retorna datos de sesion
- Al login exitoso: crea `session_id` (UUID4), guarda en Redis y PG

### Correo de confirmacion
**Archivo:** `backend/services/email_service.py`
**Variables de entorno:** `GMAIL_SENDER`, `GMAIL_APP_PASSWORD`
- SMTP SSL puerto 465 hacia smtp.gmail.com
- Correo HTML con tabla de productos, precios y total en Bs.
- Si las credenciales no estan configuradas, avisa en logs sin crashear

### Validacion transaccional
**Archivo:** `backend/middleware/validator.py`
- Bloquea pedidos con monto <= 0, nombre vacio, CI menor a 5 chars,
  correo sin @, o cantidades <= 0

---

## Variables de entorno (.env)

| Variable | Descripcion |
|---|---|
| `ANTHROPIC_API_KEY` | Key de Anthropic (console.anthropic.com) |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/ecommerce_agent` |
| `REDIS_URL` | `redis://localhost:6379/0` |
| `MAX_HISTORY_TOKENS` | Limite de contexto en memoria (default 3000) |
| `SESSION_TTL_SECONDS` | Expiracion de sesion Redis (default 7200 = 2h) |
| `GMAIL_SENDER` | Correo Gmail para envios |
| `GMAIL_APP_PASSWORD` | App Password de Gmail (16 caracteres) |

---

## Flujos de demostracion

### Flujo A — Registro y primera compra
1. Abrir widget → Registrarse (nombre, CI, correo, PIN 4 digitos)
2. Chat abre con saludo de bienvenida
3. "tienen laptops?" → agente consulta DB, responde con precios reales
4. "quiero la HP Pavilion" → resumen con precio y confirmacion
5. "si confirmo" → pedido registrado, stock descontado, correo enviado

### Flujo B — Recompra autonoma
1. Logout → Login con correo + PIN
2. Widget muestra bienvenida con ultimo pedido
3. "quiero lo mismo de antes" → recupera pedido de PostgreSQL
4. "si" → nuevo pedido sin pedir ningun dato

### Flujo C — Historial de compras
1. "que compras hice?" o "mi historial"
2. Agente llama `recuperar_historial_compras()`
3. Muestra todos los pedidos con fecha, productos y montos
4. "cuanto he gastado en total?" → suma todos los pedidos

---

## Implementacion de voz (roadmap)

Es implementable con la **Web Speech API** del navegador, sin dependencias externas:

**Reconocimiento de voz (microfono → texto):**
```javascript
const recognition = new webkitSpeechRecognition();
recognition.lang = 'es-BO';
recognition.onresult = (e) => {
  widget.textarea.value = e.results[0][0].transcript;
  widget._sendMessage();
};
recognition.start();
```
Se agrega un boton de microfono en el input bar del widget.
Compatible con Chrome y Edge. Funciona 100% local, sin API externa.

**Respuesta de voz (texto → audio):**
```javascript
const utterance = new SpeechSynthesisUtterance(textoRespuesta);
utterance.lang = 'es';
window.speechSynthesis.speak(utterance);
```
Tambien nativo del navegador, sin costo ni API externa.

Para activarlo pide: "implementa el microfono en el widget".

---

## Consultas utiles para verificar datos

```bash
# Usuarios registrados
docker exec -it aiagent-postgres-1 psql -U postgres -d ecommerce_agent \
  -c "SELECT id_cliente, nombre_completo, correo_electronico FROM usuarios_clientes;"

# Pedidos con cliente
docker exec -it aiagent-postgres-1 psql -U postgres -d ecommerce_agent \
  -c "SELECT p.id_preorden, u.nombre_completo, p.monto_total, p.fecha_creacion FROM pedidos_preorden p JOIN usuarios_clientes u ON p.id_cliente=u.id_cliente ORDER BY p.fecha_creacion DESC;"

# Detalle de pedidos
docker exec -it aiagent-postgres-1 psql -U postgres -d ecommerce_agent \
  -c "SELECT p.id_preorden, i.nombre_producto, d.cantidad_pedida, d.precio_historico FROM detalles_preorden d JOIN pedidos_preorden p ON d.id_preorden=p.id_preorden JOIN inventario_productos i ON d.id_producto=i.id_producto ORDER BY p.id_preorden DESC;"

# Stock actual
docker exec -it aiagent-postgres-1 psql -U postgres -d ecommerce_agent \
  -c "SELECT nombre_producto, stock_disponible, categoria FROM inventario_productos ORDER BY categoria;"

# Historial de chat
docker exec -it aiagent-postgres-1 psql -U postgres -d ecommerce_agent \
  -c "SELECT rol_emisor, LEFT(contenido_texto,80) as msg, fecha_emision FROM historial_memoria_chat ORDER BY fecha_emision DESC LIMIT 10;"
```
