import os
import json
import logging
import redis.asyncio as aioredis
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
SESSION_TTL = int(os.getenv("SESSION_TTL_SECONDS", "7200"))


class RedisManager:

    def __init__(self):
        self._client: aioredis.Redis | None = None

    async def _get_client(self) -> aioredis.Redis | None:
        if self._client is None:
            try:
                self._client = aioredis.from_url(
                    REDIS_URL,
                    encoding="utf-8",
                    decode_responses=True,
                )
            except Exception as e:
                logger.error(f"RedisManager: no se pudo crear cliente: {e}")
                return None
        return self._client

    async def get_session_context(self, session_id: str) -> list[dict]:
        try:
            client = await self._get_client()
            if not client:
                return []
            key = f"ctx:{session_id}"
            data = await client.get(key)
            if data:
                return json.loads(data)
            return []
        except Exception as e:
            logger.error(f"RedisManager.get_session_context: {e}")
            return []

    async def save_session_context(self, session_id: str, messages: list[dict]):
        try:
            client = await self._get_client()
            if not client:
                return
            key = f"ctx:{session_id}"
            await client.setex(key, SESSION_TTL, json.dumps(messages, ensure_ascii=False))
        except Exception as e:
            logger.error(f"RedisManager.save_session_context: {e}")

    async def get_client_data(self, session_id: str) -> dict | None:
        try:
            client = await self._get_client()
            if not client:
                return None
            key = f"client:{session_id}"
            data = await client.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"RedisManager.get_client_data: {e}")
            return None

    async def save_client_data(
        self,
        session_id: str,
        id_cliente: int,
        nombre: str,
        ci_nit: str,
        correo: str,
    ):
        try:
            client = await self._get_client()
            if not client:
                return
            key = f"client:{session_id}"
            payload = {
                "id_cliente": id_cliente,
                "nombre": nombre,
                "ci_nit": ci_nit,
                "correo": correo,
            }
            await client.setex(key, SESSION_TTL, json.dumps(payload, ensure_ascii=False))
        except Exception as e:
            logger.error(f"RedisManager.save_client_data: {e}")

    async def clear_session(self, session_id: str):
        try:
            client = await self._get_client()
            if not client:
                return
            await client.delete(f"ctx:{session_id}", f"client:{session_id}")
        except Exception as e:
            logger.error(f"RedisManager.clear_session: {e}")
