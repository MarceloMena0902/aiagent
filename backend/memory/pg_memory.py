import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from backend.db.models import (
    HistorialMemoriaChat,
    SesionesChat,
    UsuariosClientes,
    PedidosPreorden,
    DetallesPreorden,
    InventarioProductos,
)

logger = logging.getLogger(__name__)


async def save_message(
    session_id: str,
    rol: str,
    contenido: str,
    db: AsyncSession,
):
    try:
        msg = HistorialMemoriaChat(
            id_sesion_chat=session_id,
            rol_emisor=rol,
            contenido_texto=contenido,
        )
        db.add(msg)
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error(f"pg_memory.save_message: {e}")


async def load_history(session_id: str, db: AsyncSession) -> list[dict]:
    try:
        result = await db.execute(
            select(HistorialMemoriaChat)
            .where(HistorialMemoriaChat.id_sesion_chat == session_id)
            .order_by(HistorialMemoriaChat.fecha_emision)
        )
        rows = result.scalars().all()
        return [
            {"rol": r.rol_emisor, "contenido": r.contenido_texto}
            for r in rows
        ]
    except Exception as e:
        logger.error(f"pg_memory.load_history: {e}")
        return []


async def get_or_create_session(
    session_id: str,
    id_cliente: int,
    db: AsyncSession,
):
    try:
        result = await db.execute(
            select(SesionesChat).where(SesionesChat.id_sesion_chat == session_id)
        )
        sesion = result.scalar_one_or_none()
        if not sesion:
            sesion = SesionesChat(
                id_sesion_chat=session_id,
                id_cliente=id_cliente,
                estado_sesion="activa",
            )
            db.add(sesion)
            await db.commit()
        return sesion
    except Exception as e:
        await db.rollback()
        logger.error(f"pg_memory.get_or_create_session: {e}")
        return None


async def get_client_by_session(session_id: str, db: AsyncSession) -> dict | None:
    try:
        result = await db.execute(
            select(SesionesChat, UsuariosClientes)
            .join(
                UsuariosClientes,
                SesionesChat.id_cliente == UsuariosClientes.id_cliente,
            )
            .where(SesionesChat.id_sesion_chat == session_id)
        )
        row = result.first()
        if not row:
            return None
        _, usuario = row
        return {
            "id_cliente": usuario.id_cliente,
            "nombre": usuario.nombre_completo,
            "ci_nit": usuario.ci_nit,
            "correo": usuario.correo_electronico,
        }
    except Exception as e:
        logger.error(f"pg_memory.get_client_by_session: {e}")
        return None


async def get_last_order(id_cliente: int, db: AsyncSession) -> dict | None:
    try:
        result = await db.execute(
            select(PedidosPreorden)
            .where(PedidosPreorden.id_cliente == id_cliente)
            .order_by(desc(PedidosPreorden.fecha_creacion))
            .limit(1)
        )
        pedido = result.scalar_one_or_none()
        if not pedido:
            return None

        detalles_result = await db.execute(
            select(DetallesPreorden, InventarioProductos)
            .join(
                InventarioProductos,
                DetallesPreorden.id_producto == InventarioProductos.id_producto,
            )
            .where(DetallesPreorden.id_preorden == pedido.id_preorden)
        )
        detalles_rows = detalles_result.all()

        productos = []
        for detalle, producto in detalles_rows:
            productos.append(
                {
                    "id_producto": producto.id_producto,
                    "nombre_producto": producto.nombre_producto,
                    "cantidad_pedida": detalle.cantidad_pedida,
                    "precio_historico": float(detalle.precio_historico),
                }
            )

        return {
            "id_preorden": pedido.id_preorden,
            "productos": productos,
            "monto_total": float(pedido.monto_total),
            "fecha_creacion": str(pedido.fecha_creacion),
        }
    except Exception as e:
        logger.error(f"pg_memory.get_last_order: {e}")
        return None


async def get_all_orders(id_cliente: int, db: AsyncSession) -> list[dict]:
    try:
        result = await db.execute(
            select(PedidosPreorden)
            .where(PedidosPreorden.id_cliente == id_cliente)
            .order_by(desc(PedidosPreorden.fecha_creacion))
        )
        pedidos = result.scalars().all()
        if not pedidos:
            return []

        historial = []
        for pedido in pedidos:
            detalles_result = await db.execute(
                select(DetallesPreorden, InventarioProductos)
                .join(
                    InventarioProductos,
                    DetallesPreorden.id_producto == InventarioProductos.id_producto,
                )
                .where(DetallesPreorden.id_preorden == pedido.id_preorden)
            )
            productos = []
            for detalle, producto in detalles_result.all():
                productos.append({
                    "nombre_producto": producto.nombre_producto,
                    "cantidad_pedida": detalle.cantidad_pedida,
                    "precio_historico": float(detalle.precio_historico),
                })
            historial.append({
                "id_preorden": pedido.id_preorden,
                "productos": productos,
                "monto_total": float(pedido.monto_total),
                "estado": pedido.estado_logico,
                "fecha_creacion": str(pedido.fecha_creacion),
            })
        return historial
    except Exception as e:
        logger.error(f"pg_memory.get_all_orders: {e}")
        return []
