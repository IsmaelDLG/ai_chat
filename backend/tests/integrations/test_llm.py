import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.exceptions import LLMNotAvailableError
from app.integrations.llm import chat
from app.integrations.llm.tools import execute_tool


@pytest.mark.asyncio
async def test_generate_response_returns_assistant_content():
    assistant_message = SimpleNamespace(content="Hello", tool_calls=None)
    response = SimpleNamespace(choices=[SimpleNamespace(message=assistant_message)])

    with patch.object(
        chat.client.chat.completions,
        "create",
        new=AsyncMock(return_value=response),
    ) as create:
        result = await chat.generate_response([{"role": "user", "content": "Hi"}])

    assert result == "Hello"
    create.assert_awaited_once()
    assert create.await_args.kwargs["tools"] == [chat.WEB_SEARCH_TOOL]
    assert create.await_args.kwargs["tool_choice"] == "auto"


@pytest.mark.asyncio
async def test_generate_response_executes_tool_and_continues():
    tool_call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(name="web_search", arguments='{"query":"cats"}'),
    )
    tool_message = SimpleNamespace(
        content=None,
        tool_calls=[tool_call],
        model_dump=lambda **_: {"role": "assistant", "tool_calls": []},
    )
    final_message = SimpleNamespace(content="Search complete", tool_calls=None)
    responses = [
        SimpleNamespace(choices=[SimpleNamespace(message=tool_message)]),
        SimpleNamespace(choices=[SimpleNamespace(message=final_message)]),
    ]
    messages = [{"role": "user", "content": "Find cats"}]

    with (
        patch.object(
            chat.client.chat.completions,
            "create",
            new=AsyncMock(side_effect=responses),
        ) as create,
        patch(
            "app.integrations.llm.chat.execute_tool",
            new=AsyncMock(return_value='[{"title":"Cats"}]'),
        ) as execute,
    ):
        result = await chat.generate_response(messages)

    assert result == "Search complete"
    execute.assert_awaited_once_with("web_search", '{"query":"cats"}')
    assert messages[-1] == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": '[{"title":"Cats"}]',
    }
    assert create.await_count == 2


@pytest.mark.asyncio
async def test_generate_response_wraps_provider_error():
    with patch.object(
        chat.client.chat.completions,
        "create",
        new=AsyncMock(side_effect=RuntimeError("provider unavailable")),
    ):
        with pytest.raises(LLMNotAvailableError):
            await chat.generate_response([{"role": "user", "content": "Hi"}])


@pytest.mark.asyncio
async def test_generate_response_does_not_exceed_tool_round_limit():
    tool_call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(name="web_search", arguments='{"query":"cats"}'),
    )
    tool_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[tool_call],
                    model_dump=lambda **_: {"role": "assistant", "tool_calls": []},
                )
            )
        ]
    )

    with (
        patch.object(chat.settings, "llm_max_tool_calls", 1),
        patch.object(
            chat.client.chat.completions,
            "create",
            new=AsyncMock(return_value=tool_response),
        ) as create,
        patch(
            "app.integrations.llm.chat.execute_tool",
            new=AsyncMock(return_value="[]"),
        ) as execute,
    ):
        with pytest.raises(LLMNotAvailableError):
            await chat.generate_response([{"role": "user", "content": "Find cats"}])

    assert create.await_count == 2
    execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_response_yields_text_deltas():
    async def response_stream():
        for text in ("Hello", " world"):
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content=text))]
            )
            yield SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content=None))]
            )

    with patch.object(
        chat.client.chat.completions,
        "create",
        new=AsyncMock(return_value=response_stream()),
    ) as create:
        result = [
            delta
            async for delta in chat.stream_response([{"role": "user", "content": "Hi"}])
        ]

    assert result == ["Hello", " world"]
    assert create.await_args.kwargs["stream"] is True


@pytest.mark.asyncio
async def test_stream_response_executes_fragmented_tool_call_then_streams_answer():
    async def tool_call_stream():
        for tool_call_delta in (
            SimpleNamespace(
                index=0,
                id="call-1",
                type="function",
                function=SimpleNamespace(name="web_", arguments='{"que'),
            ),
            SimpleNamespace(
                index=0,
                id=None,
                type=None,
                function=SimpleNamespace(name="search", arguments='ry":"cats"}'),
            ),
        ):
            yield SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        delta=SimpleNamespace(
                            content=None, tool_calls=[tool_call_delta]
                        )
                    )
                ]
            )

    async def answer_stream():
        for text in ("Found ", "some cats"):
            yield SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        delta=SimpleNamespace(content=text, tool_calls=None)
                    )
                ]
            )

    messages = [{"role": "user", "content": "Find cats"}]
    with (
        patch.object(
            chat.client.chat.completions,
            "create",
            new=AsyncMock(side_effect=[tool_call_stream(), answer_stream()]),
        ) as create,
        patch(
            "app.integrations.llm.chat.execute_tool",
            new=AsyncMock(return_value='[{"title":"Cats"}]'),
        ) as execute,
    ):
        result = [delta async for delta in chat.stream_response(messages)]

    assert result == ["Found ", "some cats"]
    assert create.await_count == 2
    assert all(
        call.kwargs["tools"] == [chat.WEB_SEARCH_TOOL]
        and call.kwargs["tool_choice"] == "auto"
        and call.kwargs["stream"] is True
        for call in create.await_args_list
    )
    execute.assert_awaited_once_with("web_search", '{"query":"cats"}')
    assert messages[1] == {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call-1",
                "type": "function",
                "function": {
                    "name": "web_search",
                    "arguments": '{"query":"cats"}',
                },
            }
        ],
    }
    assert messages[2] == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": '[{"title":"Cats"}]',
    }


@pytest.mark.asyncio
async def test_stream_response_separates_text_before_and_after_tool_call():
    def chunk(content=None, tool_calls=None):
        delta = SimpleNamespace(content=content, tool_calls=tool_calls)
        return SimpleNamespace(choices=[SimpleNamespace(delta=delta)])

    async def search_stream(content):
        yield chunk(content=content)
        function = SimpleNamespace(name="web_search", arguments='{"query":"cats"}')
        yield chunk(
            tool_calls=[
                SimpleNamespace(
                    index=0, id="call-1", type="function", function=function
                )
            ]
        )

    async def answer_stream():
        yield chunk(content="Found ")
        yield chunk(content="some cats")

    messages = [{"role": "user", "content": "Find cats"}]
    with (
        patch.object(chat.settings, "llm_max_tool_calls", 2),
        patch.object(
            chat.client.chat.completions,
            "create",
            # La segunda búsqueda no lleva texto: no debe añadir otro separador
            new=AsyncMock(
                side_effect=[
                    search_stream("Let me search."),
                    search_stream(None),
                    answer_stream(),
                ]
            ),
        ),
        patch(
            "app.integrations.llm.chat.execute_tool", new=AsyncMock(return_value="[]")
        ),
    ):
        result = [delta async for delta in chat.stream_response(messages)]

    assert "".join(result) == "Let me search.\n\nFound some cats"
    # El separador es solo para mostrar: no se envía al modelo
    assert messages[1]["content"] == "Let me search."


@pytest.mark.asyncio
async def test_stream_response_wraps_tool_round_limit_error():
    async def tool_call_stream(call_id):
        yield SimpleNamespace(
            choices=[
                SimpleNamespace(
                    delta=SimpleNamespace(
                        content=None,
                        tool_calls=[
                            SimpleNamespace(
                                index=0,
                                id=call_id,
                                type="function",
                                function=SimpleNamespace(
                                    name="web_search", arguments='{"query":"cats"}'
                                ),
                            )
                        ],
                    )
                )
            ]
        )

    with (
        patch.object(chat.settings, "llm_max_tool_calls", 1),
        patch.object(
            chat.client.chat.completions,
            "create",
            new=AsyncMock(
                side_effect=[
                    tool_call_stream("call-1"),
                    tool_call_stream("call-2"),
                ]
            ),
        ) as create,
        patch(
            "app.integrations.llm.chat.execute_tool",
            new=AsyncMock(return_value="[]"),
        ) as execute,
    ):
        with pytest.raises(LLMNotAvailableError):
            async for _ in chat.stream_response(
                [{"role": "user", "content": "Find cats"}]
            ):
                pass

    assert create.await_count == 2
    execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_response_wraps_provider_error():
    with patch.object(
        chat.client.chat.completions,
        "create",
        new=AsyncMock(side_effect=RuntimeError("provider unavailable")),
    ):
        with pytest.raises(LLMNotAvailableError):
            async for _ in chat.stream_response([{"role": "user", "content": "Hi"}]):
                pass


@pytest.mark.asyncio
async def test_execute_tool_serializes_search_results():
    with patch(
        "app.integrations.llm.tools.web_search",
        new=AsyncMock(return_value=[{"title": "Cats"}]),
    ) as search:
        result = await execute_tool("web_search", '{"query":"cats"}')

    assert json.loads(result) == [{"title": "Cats"}]
    search.assert_awaited_once_with("cats")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("unknown", "{}"),
        ("web_search", "invalid json"),
        ("web_search", "[]"),
        ("web_search", '{"query": 42}'),
    ],
)
async def test_execute_tool_rejects_invalid_calls(name, arguments):
    with pytest.raises(ValueError):
        await execute_tool(name, arguments)


@pytest.mark.asyncio
async def test_generate_response_without_tools_omits_tool_arguments():
    assistant_message = SimpleNamespace(content="Title", tool_calls=None)
    response = SimpleNamespace(choices=[SimpleNamespace(message=assistant_message)])

    with patch.object(
        chat.client.chat.completions,
        "create",
        new=AsyncMock(return_value=response),
    ) as create:
        result = await chat.generate_response(
            [{"role": "user", "content": "Hi"}], use_tools=False
        )

    assert result == "Title"
    assert "tools" not in create.await_args.kwargs
    assert "tool_choice" not in create.await_args.kwargs


@pytest.mark.asyncio
async def test_tool_is_not_executed_without_search_quota():
    with patch(
        "app.integrations.llm.chat.execute_tool", new=AsyncMock(return_value="[]")
    ) as execute:
        denied = await chat._run_tool("web_search", "{}", AsyncMock(return_value=False))
        allowed = await chat._run_tool("web_search", "{}", AsyncMock(return_value=True))

    assert denied == chat.SEARCH_LIMIT_MESSAGE
    assert allowed == "[]"
    execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_response_ignores_chunks_without_choices():
    async def response_stream():
        yield SimpleNamespace(choices=[])
        yield SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content="Hello"))]
        )
        yield SimpleNamespace(choices=[])

    with patch.object(
        chat.client.chat.completions,
        "create",
        new=AsyncMock(return_value=response_stream()),
    ):
        result = [
            delta
            async for delta in chat.stream_response([{"role": "user", "content": "Hi"}])
        ]

    assert result == ["Hello"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("param", "other"),
    [
        ("max_tokens", "max_completion_tokens"),
        ("max_completion_tokens", "max_tokens"),
    ],
)
async def test_output_limit_uses_configured_parameter(param, other):
    async def response_stream():
        yield SimpleNamespace(choices=[])

    message = SimpleNamespace(content="Hello", tool_calls=None)
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)])

    with (
        patch.object(chat.settings, "llm_max_tokens_param", param),
        patch.object(chat.settings, "llm_max_output_tokens", 123),
        patch.object(
            chat.client.chat.completions,
            "create",
            new=AsyncMock(side_effect=[response, response_stream()]),
        ) as create,
    ):
        await chat.generate_response([{"role": "user", "content": "Hi"}])
        async for _ in chat.stream_response([{"role": "user", "content": "Hi"}]):
            pass

    assert create.await_count == 2
    for call in create.await_args_list:
        assert call.kwargs[param] == 123
        assert other not in call.kwargs


@pytest.mark.asyncio
@pytest.mark.parametrize("stream", [False, True])
async def test_provider_failure_is_logged_without_error_text(caplog, stream):
    error = RuntimeError("private prompt")
    error.status_code = 429
    messages = [{"role": "user", "content": "Hi"}]

    with (
        patch.object(
            chat.client.chat.completions, "create", new=AsyncMock(side_effect=error)
        ),
        pytest.raises(LLMNotAvailableError),
    ):
        if stream:
            async for _ in chat.stream_response(messages):
                pass
        else:
            await chat.generate_response(messages)

    (record,) = [r for r in caplog.records if r.name == chat.logger.name]
    assert record.event_name == "llm.request.failed"
    assert record.status_code == 429
    assert record.reason == "RuntimeError"
    assert "private prompt" not in caplog.text
