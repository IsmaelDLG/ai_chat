import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any

from app.core.config import get_settings
from app.core.exceptions import LLMNotAvailableError
from app.integrations.llm.client import client
from app.integrations.llm.tools import WEB_SEARCH_TOOL, execute_tool

settings = get_settings()
logger = logging.getLogger(__name__)

# Función que consume cuota de búsqueda y devuelve False si ya no queda
SearchGuard = Callable[[], Awaitable[bool]]

SEARCH_LIMIT_MESSAGE = (
    "Web search limit reached. Answer with the information you already have and "
    "tell the user that web search is temporarily unavailable."
)


def _log_failure(exc: Exception) -> None:
    # Solo el tipo y el código HTTP: el texto del error puede incluir el prompt
    logger.error(
        "llm_request_failed",
        extra={
            "event_name": "llm.request.failed",
            "reason": type(exc).__name__,
            "status_code": getattr(exc, "status_code", None),
        },
    )


def _output_limit() -> dict[str, Any]:
    return {settings.llm_max_tokens_param: settings.llm_max_output_tokens}


async def _run_tool(name: str, arguments: str, allow_search: SearchGuard | None) -> str:
    # Sin cuota no se corta la respuesta: se avisa al modelo para que siga sin buscar
    if allow_search is not None and not await allow_search():
        return SEARCH_LIMIT_MESSAGE
    return await execute_tool(name, arguments)


async def generate_response(
    messages: list[dict[str, Any]],
    use_tools: bool = True,
    allow_search: SearchGuard | None = None,
) -> str:
    # Sin herramientas (p. ej. al generar títulos) no se ofrece web_search al modelo
    tool_kwargs: dict[str, Any] = (
        {"tools": [WEB_SEARCH_TOOL], "tool_choice": "auto"} if use_tools else {}
    )
    try:
        for tool_round in range(settings.llm_max_tool_calls + 1):
            response = await client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                **_output_limit(),
                **tool_kwargs,
            )

            assistant_message = response.choices[0].message

            if not assistant_message.tool_calls:
                return assistant_message.content or ""

            if tool_round == settings.llm_max_tool_calls:
                raise RuntimeError("Maximum tool rounds exceeded")

            messages.append(assistant_message.model_dump(exclude_none=True))

            for tool_call in assistant_message.tool_calls:
                result = await _run_tool(
                    tool_call.function.name,
                    tool_call.function.arguments,
                    allow_search,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    }
                )

        raise RuntimeError("Maximum tool rounds exceeded")

    except LLMNotAvailableError:
        raise
    except Exception as exc:
        _log_failure(exc)
        raise LLMNotAvailableError() from exc


async def stream_response(
    messages: list[dict[str, Any]],
    allow_search: SearchGuard | None = None,
) -> AsyncGenerator[str, None]:
    # El texto previo a una búsqueda y la respuesta final van en párrafos distintos
    needs_separator = False
    try:
        for tool_round in range(settings.llm_max_tool_calls + 1):
            response = await client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                **_output_limit(),
                tools=[WEB_SEARCH_TOOL],
                tool_choice="auto",
                stream=True,
            )

            tool_calls: dict[int, dict[str, Any]] = {}
            assistant_content: list[str] = []

            async for chunk in response:
                # Algunos proveedores envían fragmentos sin choices (filtros de
                # contenido en Azure, estadísticas de uso)
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    assistant_content.append(delta.content)
                    if needs_separator:
                        yield "\n\n"
                        needs_separator = False
                    yield delta.content

                for tool_call_delta in getattr(delta, "tool_calls", None) or []:
                    tool_call = tool_calls.setdefault(
                        tool_call_delta.index,
                        {
                            "id": "",
                            "type": "function",
                            "function": {"name": "", "arguments": ""},
                        },
                    )
                    if tool_call_delta.id:
                        tool_call["id"] = tool_call_delta.id
                    if tool_call_delta.type:
                        tool_call["type"] = tool_call_delta.type

                    function_delta = tool_call_delta.function
                    if function_delta:
                        if function_delta.name:
                            tool_call["function"]["name"] += function_delta.name
                        if function_delta.arguments:
                            tool_call["function"][
                                "arguments"
                            ] += function_delta.arguments

            if not tool_calls:
                return

            if tool_round == settings.llm_max_tool_calls:
                raise RuntimeError("Maximum tool rounds exceeded")

            assistant_tool_calls = [tool_calls[index] for index in sorted(tool_calls)]
            if any(
                not tool_call["id"] or not tool_call["function"]["name"]
                for tool_call in assistant_tool_calls
            ):
                raise ValueError("Incomplete tool call in streamed response")

            if "".join(assistant_content).strip():
                needs_separator = True

            messages.append(
                {
                    "role": "assistant",
                    "content": "".join(assistant_content) or None,
                    "tool_calls": assistant_tool_calls,
                }
            )

            for tool_call in assistant_tool_calls:
                result = await _run_tool(
                    tool_call["function"]["name"],
                    tool_call["function"]["arguments"],
                    allow_search,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": result,
                    }
                )

        raise RuntimeError("Maximum tool rounds exceeded")
    except LLMNotAvailableError:
        raise
    except Exception as exc:
        _log_failure(exc)
        raise LLMNotAvailableError() from exc
