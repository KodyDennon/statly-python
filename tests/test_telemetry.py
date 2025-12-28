"""
Tests for telemetry and tracing in Statly Observe SDK.
"""

import time
import asyncio
import pytest
from unittest.mock import MagicMock, patch

from statly_observe import Statly, StatlyClient
from statly_observe.span import Span, SpanStatus


@pytest.fixture
def mock_transport():
    with patch("statly_observe.client.HttpTransport") as mock:
        yield mock


def test_manual_span(mock_transport):
    Statly.init(dsn="https://key@statly.live/org", debug=True)
    client = Statly.get_client()
    client._send_event = MagicMock()

    span = Statly.start_span("test_operation", tags={"env": "test"})
    assert span.name == "test_operation"
    assert span.tags["env"] == "test"
    assert span.context.trace_id is not None
    
    time.sleep(0.1)
    span.finish()
    
    assert span.duration_ms >= 100
    
    client.capture_span(span)
    
    # Verify event structure
    call_args = client._send_event.call_args[0][0]
    assert call_args.level == "span"
    assert call_args.span["name"] == "test_operation"
    assert call_args.span["duration_ms"] >= 100
    
    Statly.close()


def test_trace_decorator(mock_transport):
    Statly.init(dsn="https://key@statly.live/org")
    client = Statly.get_client()
    client.capture_span = MagicMock()

    @Statly.trace("decorated_func", tags={"version": "1.0"})
    def my_func(x, y):
        return x + y

    result = my_func(1, 2)
    assert result == 3
    
    # Verify span was captured
    assert client.capture_span.called
    span = client.capture_span.call_args[0][0]
    assert span.name == "decorated_func"
    assert span.tags["version"] == "1.0"
    
    Statly.close()


@pytest.mark.asyncio
async def test_trace_decorator_async(mock_transport):
    Statly.init(dsn="https://key@statly.live/org")
    client = Statly.get_client()
    client.capture_span = MagicMock()

    @Statly.trace("async_func")
    async def my_async_func():
        await asyncio.sleep(0.1)
        return "done"

    result = await my_async_func()
    assert result == "done"
    
    assert client.capture_span.called
    span = client.capture_span.call_args[0][0]
    assert span.name == "async_func"
    assert span.duration_ms >= 100
    
    Statly.close()


def test_nested_spans(mock_transport):
    Statly.init(dsn="https://key@statly.live/org")
    client = Statly.get_client()
    client.capture_span = MagicMock()

    @Statly.trace("parent")
    def parent_op():
        with patch("statly_observe.span.TraceContext.get_current_span") as mock_get:
            # Manually simulate nesting for now as TelemetryProvider 
            # is simplified in Phase 1
            parent_span = MagicMock()
            parent_span.context.trace_id = "parent-trace"
            parent_span.context.span_id = "parent-span"
            mock_get.return_value = parent_span
            
            child_span = Statly.start_span("child")
            assert child_span.context.trace_id == "parent-trace"
            assert child_span.context.parent_id == "parent-span"

    parent_op()
    Statly.close()
