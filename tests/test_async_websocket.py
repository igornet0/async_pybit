"""
Tests for async WebSocket API.
"""
import pytest
import asyncio
from pybit.unified_trading import AsyncWebSocket
from pybit.exceptions import InvalidChannelTypeError, TopicMismatchError


@pytest.mark.asyncio
async def test_async_websocket_context_manager():
    """Test that AsyncWebSocket works as a context manager."""
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        assert await ws.is_connected()
        assert ws.ws is not None
        assert not ws.ws.closed
    
    # After exit, connection should be closed
    assert ws.ws is None or ws.ws.closed


@pytest.mark.asyncio
async def test_async_websocket_invalid_channel_type():
    """Test that invalid channel type raises error."""
    with pytest.raises(InvalidChannelTypeError):
        AsyncWebSocket(channel_type="invalid", testnet=True)


@pytest.mark.asyncio
async def test_async_websocket_public_connection():
    """Test public WebSocket connection."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        assert await ws.is_connected()
        await ws.orderbook_stream(25, "BTCUSDT", handle_message)
        
        # Wait a bit for messages
        await asyncio.sleep(2)
        
        # Should receive at least one message
        assert len(messages_received) > 0
        # Messages should have expected structure
        for msg in messages_received:
            assert isinstance(msg, dict)


@pytest.mark.asyncio
async def test_async_websocket_orderbook_stream():
    """Test orderbook stream subscription."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.orderbook_stream(25, "BTCUSDT", handle_message)
        await asyncio.sleep(2)
        
        assert len(messages_received) > 0
        # Check message structure
        msg = messages_received[0]
        assert "topic" in msg or "data" in msg


@pytest.mark.asyncio
async def test_async_websocket_ticker_stream():
    """Test ticker stream subscription."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.ticker_stream("BTCUSDT", handle_message)
        await asyncio.sleep(2)
        
        assert len(messages_received) > 0


@pytest.mark.asyncio
async def test_async_websocket_trade_stream():
    """Test trade stream subscription."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.trade_stream("BTCUSDT", handle_message)
        await asyncio.sleep(2)
        
        assert len(messages_received) > 0


@pytest.mark.asyncio
async def test_async_websocket_kline_stream():
    """Test kline stream subscription."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.kline_stream(1, "BTCUSDT", handle_message)
        await asyncio.sleep(3)  # Klines may take longer
        
        # May or may not receive messages immediately
        # Just check that subscription doesn't fail
        assert await ws.is_connected()


@pytest.mark.asyncio
async def test_async_websocket_multiple_symbols():
    """Test subscription with multiple symbols."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.ticker_stream(["BTCUSDT", "ETHUSDT"], handle_message)
        await asyncio.sleep(2)
        
        # Should receive messages for both symbols
        assert len(messages_received) > 0


@pytest.mark.asyncio
async def test_async_websocket_public_topic_validation():
    """Test that private topics fail on public connection."""
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        with pytest.raises(TopicMismatchError):
            await ws.position_stream(lambda x: None)


@pytest.mark.asyncio
async def test_async_websocket_get_subscriptions():
    """Test getting subscription topics."""
    async def handle_message(msg):
        pass
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.orderbook_stream(25, "BTCUSDT", handle_message)
        await asyncio.sleep(0.5)
        
        topics = ws.get_subscription_topics()
        assert len(topics) > 0
        assert any("orderbook" in topic for topic in topics)


@pytest.mark.asyncio
async def test_async_websocket_spot_channel():
    """Test WebSocket connection for spot channel."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="spot", testnet=True) as ws:
        assert await ws.is_connected()
        await ws.ticker_stream("BTCUSDT", handle_message)
        await asyncio.sleep(2)
        
        assert len(messages_received) > 0

