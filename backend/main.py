import sys
import asyncio

# Forzar el uso de SelectorEventLoop en Windows para evitar el error 10054 con asyncpg
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uuid
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.db.database import init_db, get_db
from backend.db.models import InventarioProductos
from backend.auth.auth_handler import auth_handler
from backend.memory.redis_manager import RedisManager
from backend.memory.pg_memory import get_or_create_session
from backend.services.email_service import EmailService
from backend.agent.orchestrator import AgentOrchestrator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

redis_manager = RedisManager()
email_service = EmailService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("NexTech Store backend iniciado.")
    yield
    logger.info("NexTech Store backend detenido.")


app = FastAPI(title="NexTech Store API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Schemas ──────────────────────────────────────────────────────────────────

class RegisterBody(BaseModel):
    nombre_completo: str
    ci_nit: str
    correo_electronico: str
    pin: str


class LoginBody(BaseModel):
    correo_electronico: str
    pin: str


class ChatBody(BaseModel):
    session_id: str
    mensaje: str


# ── Auth endpoints ────────────────────────────────────────────────────────────

@app.post("/auth/register")
async def register(body: RegisterBody, db: AsyncSession = Depends(get_db)):
    result = await auth_handler.register_user(
        nombre=body.nombre_completo,
        ci_nit=body.ci_nit,
        correo=body.correo_electronico,
        pin=body.pin,
        db=db,
    )
    if not result["success"]:
        if result.get("error") == "correo_existe":
            raise HTTPException(
                status_code=400,
                detail="Este correo ya está registrado. Por favor inicia sesión.",
            )
        raise HTTPException(status_code=500, detail="Error al registrar usuario.")

    session_id = str(uuid.uuid4())
    await get_or_create_session(session_id, result["id_cliente"], db)
    await redis_manager.save_client_data(
        session_id,
        result["id_cliente"],
        result["nombre"],
        body.ci_nit,
        body.correo_electronico.lower().strip(),
    )

    return {
        "success": True,
        "session_id": session_id,
        "nombre": result["nombre"],
        "message": "Registro exitoso. ¡Bienvenido a NexTech Store!",
    }


@app.post("/auth/login")
async def login(body: LoginBody, db: AsyncSession = Depends(get_db)):
    result = await auth_handler.login_user(
        correo=body.correo_electronico,
        pin=body.pin,
        db=db,
    )
    if not result["success"]:
        raise HTTPException(
            status_code=401,
            detail="Correo o PIN incorrecto. Verifica tus datos.",
        )

    session_id = str(uuid.uuid4())
    await get_or_create_session(session_id, result["id_cliente"], db)
    await redis_manager.save_client_data(
        session_id,
        result["id_cliente"],
        result["nombre"],
        result["ci_nit"],
        result["correo"],
    )

    return {
        "success": True,
        "session_id": session_id,
        "nombre": result["nombre"],
        "id_cliente": result["id_cliente"],
    }


# ── Chat endpoints ────────────────────────────────────────────────────────────

@app.post("/chat")
async def chat(body: ChatBody, db: AsyncSession = Depends(get_db)):
    client_data = await redis_manager.get_client_data(body.session_id)
    if not client_data:
        raise HTTPException(
            status_code=401,
            detail="Sesión expirada. Por favor inicia sesión nuevamente.",
        )

    async def event_stream():
        orchestrator = AgentOrchestrator(
            db=db,
            redis_manager=redis_manager,
            email_service=email_service,
            session_id=body.session_id,
            client_data=client_data,
        )
        async for chunk in orchestrator.stream(body.mensaje):
            yield f"data: {json.dumps({'chunk': chunk}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/chat/welcome/{session_id}")
async def chat_welcome(session_id: str, db: AsyncSession = Depends(get_db)):
    client_data = await redis_manager.get_client_data(session_id)
    if not client_data:
        raise HTTPException(
            status_code=401,
            detail="Sesión expirada. Por favor inicia sesión nuevamente.",
        )

    orchestrator = AgentOrchestrator(
        db=db,
        redis_manager=redis_manager,
        email_service=email_service,
        session_id=session_id,
        client_data=client_data,
    )
    message = await orchestrator.get_welcome_message()
    return {"message": message}


# ── Product endpoints ─────────────────────────────────────────────────────────

@app.get("/products")
async def get_products(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(InventarioProductos))
    productos = result.scalars().all()
    return [
        {
            "id_producto": p.id_producto,
            "codigo_sku": p.codigo_sku,
            "nombre_producto": p.nombre_producto,
            "descripcion": p.descripcion,
            "categoria": p.categoria,
            "precio_unitario": float(p.precio_unitario),
            "stock_disponible": p.stock_disponible,
            "imagen_url": p.imagen_url,
        }
        for p in productos
    ]


@app.get("/products/categories")
async def get_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(InventarioProductos.categoria).distinct())
    categorias = [row[0] for row in result.fetchall() if row[0]]
    return {"categorias": sorted(categorias)}


# ── Session / Health endpoints ────────────────────────────────────────────────

@app.post("/session/new")
async def new_session():
    return {"session_id": str(uuid.uuid4())}


@app.get("/health")
async def health():
    return {"status": "ok", "model": "claude-sonnet-4-6"}


@app.get("/order/{id_preorden}", response_class=None)
async def order_page(id_preorden: int, db: AsyncSession = Depends(get_db)):
    from fastapi.responses import HTMLResponse
    from sqlalchemy import select as sa_select
    from backend.db.models import PedidosPreorden, DetallesPreorden, InventarioProductos, UsuariosClientes

    result = await db.execute(
        sa_select(PedidosPreorden, UsuariosClientes)
        .join(UsuariosClientes, PedidosPreorden.id_cliente == UsuariosClientes.id_cliente)
        .where(PedidosPreorden.id_preorden == id_preorden)
    )
    row = result.first()
    if not row:
        return HTMLResponse("<h2>Pedido no encontrado.</h2>", status_code=404)

    pedido, usuario = row
    det_result = await db.execute(
        sa_select(DetallesPreorden, InventarioProductos)
        .join(InventarioProductos, DetallesPreorden.id_producto == InventarioProductos.id_producto)
        .where(DetallesPreorden.id_preorden == id_preorden)
    )
    detalles = det_result.all()

    filas = ""
    for d, p in detalles:
        subtotal = float(d.precio_historico) * d.cantidad_pedida
        filas += f"""<tr>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;">{p.nombre_producto}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;">{d.cantidad_pedida}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:right;">Bs. {float(d.precio_historico):,.2f}</td>
            <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:right;">Bs. {subtotal:,.2f}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Pedido #{id_preorden} — NexTech Store</title>
  <style>
    body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f3f4f6;margin:0;padding:20px;}}
    .card{{max-width:560px;margin:0 auto;background:#fff;border-radius:14px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,0.1);}}
    .header{{background:#1a1a1a;padding:24px;text-align:center;color:#fff;}}
    .header h1{{margin:0;font-size:20px;}}
    .header p{{margin:6px 0 0;color:#9ca3af;font-size:13px;}}
    .badge{{background:#2563EB;color:#fff;padding:14px 24px;text-align:center;}}
    .badge h2{{margin:0;font-size:17px;}}
    .badge p{{margin:6px 0 0;color:#bfdbfe;font-size:13px;}}
    .body{{padding:24px;}}
    .info-row{{display:flex;gap:16px;margin-bottom:20px;flex-wrap:wrap;}}
    .info-box{{flex:1;background:#f9fafb;border-radius:8px;padding:14px;min-width:140px;}}
    .info-box label{{font-size:11px;text-transform:uppercase;color:#9ca3af;letter-spacing:.5px;display:block;margin-bottom:4px;}}
    .info-box span{{font-size:15px;font-weight:700;color:#1a1a1a;}}
    table{{width:100%;border-collapse:collapse;margin-top:8px;}}
    th{{background:#f9fafb;padding:10px;text-align:left;font-size:12px;color:#6b7280;border-bottom:2px solid #e5e7eb;}}
    .total-row td{{padding:12px 10px;font-weight:700;font-size:15px;}}
    .footer{{background:#1a1a1a;padding:16px;text-align:center;}}
    .footer p{{margin:0;color:#6b7280;font-size:12px;}}
  </style>
</head>
<body>
  <div class="card">
    <div class="header">
      <h1>⚡ NexTech Store</h1>
      <p>Tu tienda de tecnología en Bolivia</p>
    </div>
    <div class="badge">
      <h2>📋 Detalles del Pedido #{id_preorden}</h2>
      <p>{str(pedido.fecha_creacion)[:16].replace("T"," ")}</p>
    </div>
    <div class="body">
      <div class="info-row">
        <div class="info-box">
          <label>Cliente</label>
          <span>{usuario.nombre_completo}</span>
        </div>
        <div class="info-box">
          <label>CI / NIT</label>
          <span>{usuario.ci_nit}</span>
        </div>
        <div class="info-box">
          <label>Estado</label>
          <span>{pedido.estado_logico.replace("_"," ").title()}</span>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>Producto</th><th style="text-align:center;">Cant.</th>
            <th style="text-align:right;">P. Unit.</th><th style="text-align:right;">Subtotal</th>
          </tr>
        </thead>
        <tbody>{filas}</tbody>
        <tfoot>
          <tr class="total-row">
            <td colspan="3" style="text-align:right;color:#1a1a1a;">TOTAL</td>
            <td style="text-align:right;color:#2563EB;">Bs. {float(pedido.monto_total):,.2f}</td>
          </tr>
        </tfoot>
      </table>
    </div>
    <div class="footer"><p>NexTech Store — Proyecto de Grado UNIVALLE 2026</p></div>
  </div>
</body>
</html>"""
    return HTMLResponse(html)
