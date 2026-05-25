import hashlib
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.db.models import UsuariosClientes

logger = logging.getLogger(__name__)


class AuthHandler:

    @staticmethod
    def hash_pin(pin: str) -> str:
        return hashlib.sha256(pin.encode()).hexdigest()

    async def register_user(
        self,
        nombre: str,
        ci_nit: str,
        correo: str,
        pin: str,
        db: AsyncSession,
    ) -> dict:
        try:
            result = await db.execute(
                select(UsuariosClientes).where(
                    UsuariosClientes.correo_electronico == correo.lower().strip()
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                return {"success": False, "error": "correo_existe"}

            pin_hash = self.hash_pin(pin)
            nuevo = UsuariosClientes(
                nombre_completo=nombre.strip(),
                ci_nit=ci_nit.strip(),
                correo_electronico=correo.lower().strip(),
                pin_hash=pin_hash,
            )
            db.add(nuevo)
            await db.commit()
            await db.refresh(nuevo)
            return {
                "success": True,
                "id_cliente": nuevo.id_cliente,
                "nombre": nuevo.nombre_completo,
            }
        except Exception as e:
            await db.rollback()
            logger.error(f"Error en register_user: {e}")
            return {"success": False, "error": str(e)}

    async def login_user(
        self,
        correo: str,
        pin: str,
        db: AsyncSession,
    ) -> dict:
        try:
            result = await db.execute(
                select(UsuariosClientes).where(
                    UsuariosClientes.correo_electronico == correo.lower().strip()
                )
            )
            usuario = result.scalar_one_or_none()
            if not usuario:
                return {"success": False, "error": "credenciales_invalidas"}

            pin_hash = self.hash_pin(pin)
            if pin_hash != usuario.pin_hash:
                return {"success": False, "error": "credenciales_invalidas"}

            return {
                "success": True,
                "id_cliente": usuario.id_cliente,
                "nombre": usuario.nombre_completo,
                "ci_nit": usuario.ci_nit,
                "correo": usuario.correo_electronico,
            }
        except Exception as e:
            logger.error(f"Error en login_user: {e}")
            return {"success": False, "error": str(e)}

    async def get_user_by_id(
        self,
        id_cliente: int,
        db: AsyncSession,
    ) -> dict | None:
        try:
            result = await db.execute(
                select(UsuariosClientes).where(
                    UsuariosClientes.id_cliente == id_cliente
                )
            )
            usuario = result.scalar_one_or_none()
            if not usuario:
                return None
            return {
                "id_cliente": usuario.id_cliente,
                "nombre": usuario.nombre_completo,
                "ci_nit": usuario.ci_nit,
                "correo": usuario.correo_electronico,
                "telefono": usuario.telefono,
                "fecha_registro": str(usuario.fecha_registro),
            }
        except Exception as e:
            logger.error(f"Error en get_user_by_id: {e}")
            return None


auth_handler = AuthHandler()
