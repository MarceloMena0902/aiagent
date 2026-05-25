from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    Integer, String, Text, Numeric, DateTime,
    ForeignKey, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


class UsuariosClientes(Base):
    __tablename__ = "usuarios_clientes"

    id_cliente: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre_completo: Mapped[str] = mapped_column(String(150), nullable=False)
    ci_nit: Mapped[str] = mapped_column(String(20), nullable=False)
    correo_electronico: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    pin_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    telefono: Mapped[str | None] = mapped_column(String(15), nullable=True)
    fecha_registro: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    sesiones: Mapped[list["SesionesChat"]] = relationship(back_populates="cliente")
    pedidos: Mapped[list["PedidosPreorden"]] = relationship(back_populates="cliente")


class SesionesChat(Base):
    __tablename__ = "sesiones_chat"

    id_sesion_chat: Mapped[str] = mapped_column(String(100), primary_key=True)
    id_cliente: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("usuarios_clientes.id_cliente"), nullable=True
    )
    fecha_inicio: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    estado_sesion: Mapped[str] = mapped_column(String(20), default="activa")

    cliente: Mapped["UsuariosClientes | None"] = relationship(back_populates="sesiones")
    mensajes: Mapped[list["HistorialMemoriaChat"]] = relationship(back_populates="sesion")
    pedidos: Mapped[list["PedidosPreorden"]] = relationship(back_populates="sesion")


class HistorialMemoriaChat(Base):
    __tablename__ = "historial_memoria_chat"

    id_mensaje: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_sesion_chat: Mapped[str | None] = mapped_column(
        String(100), ForeignKey("sesiones_chat.id_sesion_chat"), nullable=True
    )
    rol_emisor: Mapped[str] = mapped_column(String(20), nullable=False)
    contenido_texto: Mapped[str] = mapped_column(Text, nullable=False)
    fecha_emision: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    sesion: Mapped["SesionesChat | None"] = relationship(back_populates="mensajes")


class InventarioProductos(Base):
    __tablename__ = "inventario_productos"

    id_producto: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo_sku: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    nombre_producto: Mapped[str] = mapped_column(String(100), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    categoria: Mapped[str | None] = mapped_column(String(50), nullable=True)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stock_disponible: Mapped[int] = mapped_column(Integer, nullable=False)
    imagen_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    detalles: Mapped[list["DetallesPreorden"]] = relationship(back_populates="producto")


class PedidosPreorden(Base):
    __tablename__ = "pedidos_preorden"

    id_preorden: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_cliente: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("usuarios_clientes.id_cliente"), nullable=True
    )
    id_sesion_chat: Mapped[str | None] = mapped_column(
        String(100), ForeignKey("sesiones_chat.id_sesion_chat"), nullable=True
    )
    monto_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estado_logico: Mapped[str] = mapped_column(String(25), default="pendiente_pago")
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    cliente: Mapped["UsuariosClientes | None"] = relationship(back_populates="pedidos")
    sesion: Mapped["SesionesChat | None"] = relationship(back_populates="pedidos")
    detalles: Mapped[list["DetallesPreorden"]] = relationship(back_populates="pedido")


class DetallesPreorden(Base):
    __tablename__ = "detalles_preorden"

    id_detalle: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_preorden: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("pedidos_preorden.id_preorden"), nullable=True
    )
    id_producto: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("inventario_productos.id_producto"), nullable=True
    )
    cantidad_pedida: Mapped[int] = mapped_column(Integer, nullable=False)
    precio_historico: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    pedido: Mapped["PedidosPreorden | None"] = relationship(back_populates="detalles")
    producto: Mapped["InventarioProductos | None"] = relationship(back_populates="detalles")
