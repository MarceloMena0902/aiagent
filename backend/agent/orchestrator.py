import logging
from typing import AsyncGenerator
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from langgraph.prebuilt import create_react_agent
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.tools import create_tools
from backend.memory.redis_manager import RedisManager
from backend.memory.pg_memory import (
    save_message,
    load_history,
    get_or_create_session,
    get_last_order,
)
from backend.services.email_service import EmailService

logger = logging.getLogger(__name__)


class AgentOrchestrator:

    def __init__(
        self,
        db: AsyncSession,
        redis_manager: RedisManager,
        email_service: EmailService,
        session_id: str,
        client_data: dict,
    ):
        self.db = db
        self.redis_manager = redis_manager
        self.email_service = email_service
        self.session_id = session_id
        self.client_data = client_data

        self.llm = ChatAnthropic(
            model="claude-sonnet-4-6",
            max_tokens=800,
            streaming=True,
        )

        self.tools = create_tools(
            session_id=session_id,
            db=db,
            redis_mgr=redis_manager,
            email_svc=email_service,
        )

        nombre = client_data.get("nombre", "")
        ci_nit = client_data.get("ci_nit", "")
        correo = client_data.get("correo", "")
        dynamic_prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"== DATOS DEL CLIENTE AUTENTICADO ==\n"
            f"Nombre: {nombre}\n"
            f"CI/NIT: {ci_nit}\n"
            f"Correo: {correo}\n"
            f"Puedes decirle su nombre cuando te lo pregunte. "
            f"Usa estos datos automáticamente al registrar pedidos."
        )
        self.agent = create_react_agent(
            self.llm,
            self.tools,
            prompt=SystemMessage(content=dynamic_prompt),
        )

    async def get_welcome_message(self) -> str:
        nombre = self.client_data.get("nombre", "Cliente")
        id_cliente = self.client_data.get("id_cliente")

        ultimo_pedido = None
        if id_cliente:
            try:
                ultimo_pedido = await get_last_order(id_cliente, self.db)
            except Exception as e:
                logger.error(f"get_welcome_message: error recuperando último pedido: {e}")

        if ultimo_pedido and ultimo_pedido.get("productos"):
            productos = ultimo_pedido["productos"]
            if len(productos) == 1:
                resumen = f"1x {productos[0]['nombre_producto']} (Bs. {ultimo_pedido['monto_total']:,.2f})"
            else:
                nombres = ", ".join(p["nombre_producto"] for p in productos[:2])
                if len(productos) > 2:
                    nombres += f" y {len(productos) - 2} más"
                resumen = f"{nombres} — Total: Bs. {ultimo_pedido['monto_total']:,.2f}"

            return (
                f"¡Hola {nombre}! Bienvenido de nuevo a NexTech Store. "
                f"Tu último pedido fue: {resumen}. "
                f"¿Lo repetimos o en qué te puedo ayudar hoy?"
            )
        else:
            return (
                f"¡Hola {nombre}! Bienvenido a NexTech Store. "
                f"¿En qué te puedo ayudar hoy? "
                f"Puedo ayudarte a consultar productos y realizar pedidos."
            )

    async def stream(self, mensaje: str) -> AsyncGenerator[str, None]:
        try:
            id_cliente = self.client_data.get("id_cliente")
            nombre = self.client_data.get("nombre", "")
            ci_nit = self.client_data.get("ci_nit", "")
            correo = self.client_data.get("correo", "")

            # Ensure session exists in PG
            await get_or_create_session(self.session_id, id_cliente, self.db)

            # Load context: Redis first, fallback to PG
            context = await self.redis_manager.get_session_context(self.session_id)
            if not context:
                pg_history = await load_history(self.session_id, self.db)
                context = pg_history

            # Save client data in Redis
            await self.redis_manager.save_client_data(
                self.session_id, id_cliente, nombre, ci_nit, correo
            )

            # Build message list
            messages = []
            for entry in context:
                rol = entry.get("rol", entry.get("rol_emisor", "human"))
                contenido = entry.get("contenido", entry.get("contenido_texto", ""))
                if rol == "human":
                    messages.append(HumanMessage(content=contenido))
                elif rol == "ai":
                    messages.append(AIMessage(content=contenido))

            messages.append(HumanMessage(content=mensaje))

            # Stream agent response
            full_response = ""
            async for event in self.agent.astream(
                {"messages": messages},
                stream_mode="messages",
            ):
                # LangGraph yields (message_chunk, metadata) tuples
                if isinstance(event, tuple):
                    msg, metadata = event
                else:
                    msg = event
                    metadata = {}

                # Skip tool result messages (raw tool outputs — never show to user)
                if isinstance(msg, ToolMessage):
                    continue

                # Skip tool call invocations
                if getattr(msg, "tool_calls", None):
                    continue

                # Only process AI message chunks
                msg_type = type(msg).__name__
                if "Human" in msg_type or "Tool" in msg_type:
                    continue

                # Extract text content (string or list of blocks)
                content = getattr(msg, "content", None)
                if not content:
                    continue

                if isinstance(content, str):
                    chunk = content
                elif isinstance(content, list):
                    chunk = "".join(
                        block.get("text", "") if isinstance(block, dict) else str(block)
                        for block in content
                    )
                else:
                    chunk = str(content)

                if chunk:
                    full_response += chunk
                    yield chunk

            # Persist to PG
            if mensaje:
                await save_message(self.session_id, "human", mensaje, self.db)
            if full_response:
                await save_message(self.session_id, "ai", full_response, self.db)

            # Update Redis context
            context.append({"rol": "human", "contenido": mensaje})
            context.append({"rol": "ai", "contenido": full_response})

            # Trim to avoid token overflow
            import os
            max_tokens = int(os.getenv("MAX_HISTORY_TOKENS", "3000"))
            while len(str(context)) > max_tokens * 4 and len(context) > 4:
                context = context[2:]

            await self.redis_manager.save_session_context(self.session_id, context)

        except Exception as e:
            logger.error(f"AgentOrchestrator.stream error: {e}")
            yield f"Lo siento, ocurrió un error procesando tu mensaje. Por favor intenta nuevamente."
