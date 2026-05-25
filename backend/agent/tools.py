import json
import logging
import urllib.parse
from datetime import datetime
from langchain_core.tools import tool
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, update
from backend.db.models import InventarioProductos, PedidosPreorden, DetallesPreorden
from backend.memory.redis_manager import RedisManager
from backend.memory.pg_memory import get_last_order, get_all_orders
from backend.middleware.validator import ValidadorTransaccional
from backend.services.email_service import EmailService

logger = logging.getLogger(__name__)


def _stock_label(stock: int) -> str:
    if stock == 0:
        return "Sin stock"
    if stock <= 3:
        return f"¡Solo {stock} disponibles!"
    return f"{stock} disponibles"


def create_tools(
    session_id: str,
    db: AsyncSession,
    redis_mgr: RedisManager,
    email_svc: EmailService,
) -> list:

    @tool
    async def consultar_inventario(nombre_producto: str) -> str:
        """Consulta el inventario por nombre o categoría. Úsalo siempre antes de mencionar precios."""
        try:
            pattern = f"%{nombre_producto}%"
            result = await db.execute(
                select(InventarioProductos).where(
                    or_(
                        InventarioProductos.nombre_producto.ilike(pattern),
                        InventarioProductos.categoria.ilike(pattern),
                    )
                )
            )
            productos = result.scalars().all()
            if not productos:
                return f"No encontré productos para '{nombre_producto}'. Intenta con otro nombre o categoría."

            lines = [f"Encontré {len(productos)} producto(s):\n"]
            refs = []
            for p in productos:
                lines.append(
                    f"- {p.nombre_producto} — Bs. {float(p.precio_unitario):,.2f} — "
                    f"{_stock_label(p.stock_disponible)} — {p.categoria}"
                )
                if p.descripcion:
                    lines.append(f"  {p.descripcion}")
                refs.append(f"  {p.id_producto}={p.nombre_producto}")
            lines.append("\n[REFERENCIAS INTERNAS — NO MOSTRAR AL USUARIO, solo usar en registrar_preorden]")
            lines.extend(refs)
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"consultar_inventario error: {e}")
            return f"Error al consultar inventario: {e}"

    @tool
    async def verificar_stock(id_producto: int, cantidad: int) -> str:
        """Verifica si hay stock suficiente para un producto antes de registrar el pedido."""
        try:
            result = await db.execute(
                select(InventarioProductos).where(
                    InventarioProductos.id_producto == id_producto
                )
            )
            producto = result.scalar_one_or_none()
            if not producto:
                return "Producto no encontrado."
            if producto.stock_disponible >= cantidad:
                return (
                    f"{producto.nombre_producto}: hay {producto.stock_disponible} unidades disponibles. "
                    f"Precio unitario: Bs. {float(producto.precio_unitario):,.2f}. "
                    f"Cantidad solicitada ({cantidad}) disponible: Sí."
                )
            else:
                return (
                    f"{producto.nombre_producto}: stock insuficiente. "
                    f"Solicitado: {cantidad}, disponible: {producto.stock_disponible}."
                )
        except Exception as e:
            logger.error(f"verificar_stock error: {e}")
            return f"Error al verificar stock: {e}"

    @tool
    async def recuperar_ultima_compra(dummy: str = "") -> str:
        """Recupera el último pedido del cliente para la opción de recompra rápida."""
        try:
            client_data = await redis_mgr.get_client_data(session_id)
            if not client_data:
                return "No hay sesión activa."
            ultimo = await get_last_order(client_data["id_cliente"], db)
            if not ultimo:
                return "El cliente no tiene pedidos anteriores."
            fecha = ultimo["fecha_creacion"][:10]
            lines = [f"Último pedido #{ultimo['id_preorden']} del {fecha}:"]
            refs = []
            for p in ultimo["productos"]:
                subtotal = p["precio_historico"] * p["cantidad_pedida"]
                lines.append(
                    f"  - {p['nombre_producto']} x{p['cantidad_pedida']} "
                    f"— Bs. {p['precio_historico']:,.2f} c/u = Bs. {subtotal:,.2f}"
                )
                refs.append(f"  {p['id_producto']}={p['nombre_producto']}")
            lines.append(f"  Total: Bs. {ultimo['monto_total']:,.2f}")
            lines.append("\n[REFERENCIAS INTERNAS — NO MOSTRAR AL USUARIO, solo usar en registrar_preorden]")
            lines.extend(refs)
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"recuperar_ultima_compra error: {e}")
            return f"Error al recuperar última compra: {e}"

    @tool
    async def recuperar_historial_compras(dummy: str = "") -> str:
        """Recupera todo el historial de compras del cliente. Úsalo cuando pregunte por sus pedidos anteriores o historial."""
        try:
            client_data = await redis_mgr.get_client_data(session_id)
            if not client_data:
                return "No hay sesión activa."
            historial = await get_all_orders(client_data["id_cliente"], db)
            if not historial:
                return "El cliente no tiene compras anteriores en NexTech Store."

            total_gastado = sum(p["monto_total"] for p in historial)
            lines = [f"Historial completo — {len(historial)} pedido(s), total gastado: Bs. {total_gastado:,.2f}\n"]
            for pedido in historial:
                fecha = pedido["fecha_creacion"][:10]
                lines.append(f"Pedido #{pedido['id_preorden']} — {fecha} — Bs. {pedido['monto_total']:,.2f}")
                for p in pedido["productos"]:
                    lines.append(f"  • {p['nombre_producto']} x{p['cantidad_pedida']} — Bs. {p['precio_historico']:,.2f}")
                lines.append("")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"recuperar_historial_compras error: {e}")
            return f"Error al recuperar historial: {e}"

    @tool
    async def registrar_preorden(productos_json: str) -> str:
        """Registra un pedido. productos_json: '[{\"id_producto\": 1, \"cantidad\": 2}]'"""
        try:
            try:
                items_input = json.loads(productos_json)
            except json.JSONDecodeError:
                return "Error: el formato de productos no es válido. Usa [{\"id_producto\": N, \"cantidad\": N}]"

            client_data = await redis_mgr.get_client_data(session_id)
            if not client_data:
                return "Sesión expirada. El cliente debe iniciar sesión nuevamente."

            id_cliente = client_data["id_cliente"]
            nombre = client_data["nombre"]
            ci_nit = client_data["ci_nit"]
            correo = client_data["correo"]

            items_detalle = []
            monto_total = 0.0

            for item in items_input:
                id_prod = int(item.get("id_producto", 0))
                cantidad = int(item.get("cantidad", 1))
                result = await db.execute(
                    select(InventarioProductos).where(InventarioProductos.id_producto == id_prod)
                )
                producto = result.scalar_one_or_none()
                if not producto:
                    return f"Error: producto con referencia {id_prod} no encontrado."
                if producto.stock_disponible < cantidad:
                    return (
                        f"Stock insuficiente para {producto.nombre_producto}. "
                        f"Disponible: {producto.stock_disponible}, solicitado: {cantidad}."
                    )
                subtotal = float(producto.precio_unitario) * cantidad
                monto_total += subtotal
                items_detalle.append({
                    "id_producto": id_prod,
                    "nombre_producto": producto.nombre_producto,
                    "cantidad_pedida": cantidad,
                    "precio_historico": float(producto.precio_unitario),
                })

            validador = ValidadorTransaccional()
            validacion = validador.validar_preorden(monto_total, nombre, ci_nit, correo, items_detalle)
            if not validacion["valido"]:
                return f"Pedido no válido: {validacion['razon']}"

            pedido = PedidosPreorden(
                id_cliente=id_cliente,
                id_sesion_chat=session_id,
                monto_total=monto_total,
                estado_logico="pendiente_pago",
            )
            db.add(pedido)
            await db.flush()

            for item in items_detalle:
                await db.execute(
                    update(InventarioProductos)
                    .where(InventarioProductos.id_producto == item["id_producto"])
                    .values(stock_disponible=InventarioProductos.stock_disponible - item["cantidad_pedida"])
                )
                db.add(DetallesPreorden(
                    id_preorden=pedido.id_preorden,
                    id_producto=item["id_producto"],
                    cantidad_pedida=item["cantidad_pedida"],
                    precio_historico=item["precio_historico"],
                ))

            await db.commit()
            await db.refresh(pedido)

            resumen = ", ".join(
                f"{i['nombre_producto']} x{i['cantidad_pedida']}" for i in items_detalle
            )

            return (
                f"PEDIDO_OK\n"
                f"id={pedido.id_preorden}\n"
                f"resumen={resumen}\n"
                f"total={monto_total:.2f}\n"
                f"[ACCION: llamar simular_pago(id_preorden={pedido.id_preorden}, metodo=METODO_ELEGIDO)]"
            )

        except Exception as e:
            await db.rollback()
            logger.error(f"registrar_preorden error: {e}")
            return f"Error al registrar el pedido: {e}"

    @tool
    async def simular_pago(id_preorden: int, metodo: str) -> str:
        """Simula el proceso de pago. metodo puede ser 'qr' o 'tarjeta'. Llama después de registrar_preorden()."""
        try:
            metodo = metodo.lower().strip()

            if metodo == "tarjeta":
                result = await db.execute(
                    select(PedidosPreorden).where(PedidosPreorden.id_preorden == id_preorden)
                )
                pedido = result.scalar_one_or_none()
                if not pedido:
                    return f"No se encontró el pedido #{id_preorden}."

                det_result = await db.execute(
                    select(DetallesPreorden, InventarioProductos)
                    .join(InventarioProductos, DetallesPreorden.id_producto == InventarioProductos.id_producto)
                    .where(DetallesPreorden.id_preorden == id_preorden)
                )
                detalles = det_result.all()
                productos = [
                    {
                        "nombre_producto": p.nombre_producto,
                        "cantidad_pedida": d.cantidad_pedida,
                        "precio_historico": float(d.precio_historico),
                    }
                    for d, p in detalles
                ]

                client_data = await redis_mgr.get_client_data(session_id)
                correo_enviado = False
                if client_data:
                    fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M")
                    correo_enviado = email_svc.send_order_confirmation(
                        destinatario_correo=client_data["correo"],
                        destinatario_nombre=client_data["nombre"],
                        id_preorden=id_preorden,
                        productos=productos,
                        monto_total=float(pedido.monto_total),
                        fecha=fecha_str,
                    )

                correo_txt = (
                    f"Correo de confirmación enviado a {client_data['correo']}." if correo_enviado
                    else "No se pudo enviar correo (verificar configuración Gmail)."
                )

                return (
                    f"METODO_TARJETA\n"
                    f"Pedido #{id_preorden} confirmado. Total: Bs. {float(pedido.monto_total):,.2f}\n"
                    f"{correo_txt}\n"
                    "La integración completa con pasarela de pagos (Stripe/Paymentez) estará disponible próximamente."
                )

            if metodo == "qr":
                result = await db.execute(
                    select(PedidosPreorden).where(PedidosPreorden.id_preorden == id_preorden)
                )
                pedido = result.scalar_one_or_none()
                if not pedido:
                    return f"No se encontró el pedido #{id_preorden}."

                # Fetch order line items
                det_result = await db.execute(
                    select(DetallesPreorden, InventarioProductos)
                    .join(InventarioProductos, DetallesPreorden.id_producto == InventarioProductos.id_producto)
                    .where(DetallesPreorden.id_preorden == id_preorden)
                )
                detalles = det_result.all()

                client_data = await redis_mgr.get_client_data(session_id)
                cliente_nombre = client_data["nombre"] if client_data else "Cliente"
                cliente_ci = client_data.get("ci_nit", "") if client_data else ""

                # Build JSON payload embedded directly in the QR
                qr_payload = {
                    "nextech_pedido": id_preorden,
                    "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "cliente": cliente_nombre,
                    "ci_nit": cliente_ci,
                    "productos": [
                        {
                            "nombre": p.nombre_producto,
                            "cantidad": d.cantidad_pedida,
                            "precio_unit_bs": float(d.precio_historico),
                            "subtotal_bs": round(float(d.precio_historico) * d.cantidad_pedida, 2),
                        }
                        for d, p in detalles
                    ],
                    "total_bs": float(pedido.monto_total),
                }
                qr_json = json.dumps(qr_payload, ensure_ascii=False, separators=(",", ":"))
                qr_data = urllib.parse.quote(qr_json, safe="")
                qr_img_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={qr_data}"

                # Send QR by email
                correo_enviado = False
                if client_data:
                    correo_enviado = email_svc.send_qr_email(
                        destinatario_correo=client_data["correo"],
                        destinatario_nombre=client_data["nombre"],
                        id_preorden=id_preorden,
                        monto_total=float(pedido.monto_total),
                        qr_img_url=qr_img_url,
                    )

                correo_txt = (
                    "También se envió el QR a tu correo." if correo_enviado
                    else "No se pudo enviar el QR por correo (verificar configuración Gmail)."
                )

                return (
                    f"METODO_QR\n"
                    f"QR_URL:{qr_img_url}\n"
                    f"Pedido #{id_preorden} — Total: Bs. {float(pedido.monto_total):,.2f}\n"
                    f"{correo_txt}\n"
                    f"El QR contiene los datos completos del pedido en formato JSON. "
                    f"Al escanearlo con cualquier teléfono se verá la información de la compra sin necesidad de internet."
                )

            return "Método de pago no reconocido. Elige 'qr' o 'tarjeta'."

        except Exception as e:
            logger.error(f"simular_pago error: {e}")
            return f"Error al procesar pago: {e}"

    return [
        consultar_inventario,
        verificar_stock,
        recuperar_ultima_compra,
        recuperar_historial_compras,
        registrar_preorden,
        simular_pago,
    ]
