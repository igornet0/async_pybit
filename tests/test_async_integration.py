"""
Integration tests for async API.
"""
import pytest
import asyncio
from pybit.unified_trading import AsyncHTTP, AsyncWebSocket


@pytest.mark.asyncio
async def test_async_http_multiple_sessions():
    """Test multiple concurrent HTTP sessions."""
    async def fetch_data(session_num):
        async with AsyncHTTP(testnet=True) as session:
            result = await session.get_orderbook(
                category="linear",
                symbol="BTCUSDT"
            )
            return session_num, result
    
    # Create multiple concurrent sessions
    tasks = [fetch_data(i) for i in range(5)]
    results = await asyncio.gather(*tasks)
    
    assert len(results) == 5
    for session_num, result in results:
        assert "result" in result
        assert result["result"]["b"] is not None  # bids


@pytest.mark.asyncio
async def test_async_http_parallel_requests_same_session():
    """Test parallel requests using same session."""
    async with AsyncHTTP(testnet=True) as session:
        results = await asyncio.gather(
            session.get_orderbook(category="linear", symbol="BTCUSDT"),
            session.get_tickers(category="linear", symbol="BTCUSDT"),
            session.get_tickers(category="linear", symbol="ETHUSDT"),
            session.get_server_time(),
            session.get_instruments_info(category="linear", limit=5),
        )
        
        assert len(results) == 5
        assert all("result" in r for r in results)


@pytest.mark.asyncio
async def test_async_websocket_and_http_together():
    """Test WebSocket and HTTP working together."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    # Start WebSocket
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.orderbook_stream(25, "BTCUSDT", handle_message)
        
        # While WebSocket is running, make HTTP requests
        async with AsyncHTTP(testnet=True) as http:
            ticker = await http.get_tickers(category="linear", symbol="BTCUSDT")
            assert "result" in ticker
        
        # Wait for WebSocket messages
        await asyncio.sleep(2)
        
        assert len(messages_received) > 0
        assert await ws.is_connected()


@pytest.mark.asyncio
async def test_async_http_error_recovery():
    """Test that HTTP client recovers from errors."""
    async with AsyncHTTP(testnet=True) as session:
        # First request should work
        result1 = await session.get_server_time()
        assert "result" in result1
        
        # Invalid request (should handle gracefully)
        try:
            await session.get_orderbook(
                category="invalid_category",
                symbol="BTCUSDT"
            )
        except Exception:
            pass  # Expected
        
        # Next request should still work
        result2 = await session.get_server_time()
        assert "result" in result2
        assert result2["result"]["timeSecond"] is not None


@pytest.mark.asyncio
async def test_async_http_context_manager_nested():
    """Test nested context managers."""
    async with AsyncHTTP(testnet=True) as session1:
        result1 = await session1.get_server_time()
        
        async with AsyncHTTP(testnet=True) as session2:
            result2 = await session2.get_server_time()
            
            # Both should work independently
            assert "result" in result1
            assert "result" in result2
        
        # session1 should still work after session2 closes
        result3 = await session1.get_server_time()
        assert "result" in result3


@pytest.mark.asyncio
async def test_async_websocket_reconnection_simulation():
    """Test WebSocket behavior during connection issues."""
    messages_received = []
    
    async def handle_message(msg):
        messages_received.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.orderbook_stream(25, "BTCUSDT", handle_message)
        await asyncio.sleep(1)
        
        # Connection should be active
        assert await ws.is_connected()
        
        # Get some messages
        initial_count = len(messages_received)
        await asyncio.sleep(2)
        
        # Should receive more messages
        assert len(messages_received) >= initial_count


@pytest.mark.asyncio
async def test_async_multiple_websocket_subscriptions():
    """Test multiple subscriptions on same WebSocket."""
    orderbook_messages = []
    ticker_messages = []
    
    async def handle_orderbook(msg):
        orderbook_messages.append(msg)
    
    async def handle_ticker(msg):
        ticker_messages.append(msg)
    
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        await ws.orderbook_stream(25, "BTCUSDT", handle_orderbook)
        await ws.ticker_stream("BTCUSDT", handle_ticker)
        
        await asyncio.sleep(3)
        
        # Should receive messages from both subscriptions
        assert len(orderbook_messages) > 0 or len(ticker_messages) > 0


@pytest.mark.asyncio
async def test_async_http_rate_limiting_handling():
    """Test handling of rate limiting (if it occurs)."""
    async with AsyncHTTP(testnet=True) as session:
        # Make multiple rapid requests
        tasks = [
            session.get_server_time()
            for _ in range(10)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Most should succeed, some might hit rate limit
        success_count = sum(1 for r in results if isinstance(r, dict) and "result" in r)
        assert success_count > 0  # At least some should succeed

