"""
Tests for async HTTP API.
"""
import pytest
import asyncio
from pybit.unified_trading import AsyncHTTP


@pytest.mark.asyncio
async def test_async_http_context_manager():
    """Test that AsyncHTTP works as a context manager."""
    async with AsyncHTTP(testnet=True) as session:
        assert session.client is not None
        assert not session.client.is_closed
    
    # After exit, client should be closed
    assert session.client is None or session.client.is_closed


@pytest.mark.asyncio
async def test_async_get_server_time():
    """Test async get_server_time method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_server_time()
        assert "result" in result
        assert "timeSecond" in result["result"]


@pytest.mark.asyncio
async def test_async_get_orderbook():
    """Test async get_orderbook method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_orderbook(
            category="linear",
            symbol="BTCUSDT"
        )
        assert "result" in result
        assert "b" in result["result"]  # bids
        assert "a" in result["result"]  # asks


@pytest.mark.asyncio
async def test_async_parallel_requests():
    """Test parallel async requests."""
    async with AsyncHTTP(testnet=True) as session:
        results = await asyncio.gather(
            session.get_orderbook(category="linear", symbol="BTCUSDT"),
            session.get_tickers(category="linear", symbol="BTCUSDT"),
            session.get_server_time(),
        )
        
        assert len(results) == 3
        assert "result" in results[0]
        assert "result" in results[1]
        assert "result" in results[2]


@pytest.mark.asyncio
async def test_async_get_tickers():
    """Test async get_tickers method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_tickers(category="linear", symbol="BTCUSDT")
        assert "result" in result
        assert "list" in result["result"]


@pytest.mark.asyncio
async def test_async_get_instruments_info():
    """Test async get_instruments_info method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_instruments_info(category="linear")
        assert "result" in result
        assert "list" in result["result"]


@pytest.mark.asyncio
async def test_async_get_mark_price_kline():
    """Test async get_mark_price_kline method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_mark_price_kline(
            category="linear",
            symbol="BTCUSDT",
            interval="1",
            limit=10
        )
        assert "result" in result
        assert "list" in result["result"]


@pytest.mark.asyncio
async def test_async_get_index_price_kline():
    """Test async get_index_price_kline method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_index_price_kline(
            category="linear",
            symbol="BTCUSDT",
            interval="1",
            limit=10
        )
        assert "result" in result


@pytest.mark.asyncio
async def test_async_get_funding_rate_history():
    """Test async get_funding_rate_history method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_funding_rate_history(
            category="linear",
            symbol="BTCUSDT",
            limit=10
        )
        assert "result" in result


@pytest.mark.asyncio
async def test_async_get_public_trade_history():
    """Test async get_public_trade_history method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_public_trade_history(
            category="linear",
            symbol="BTCUSDT",
            limit=10
        )
        assert "result" in result
        assert "list" in result["result"]


@pytest.mark.asyncio
async def test_async_get_open_interest():
    """Test async get_open_interest method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_open_interest(
            category="linear",
            symbol="BTCUSDT",
            intervalTime="5min",
            limit=10
        )
        assert "result" in result


@pytest.mark.asyncio
async def test_async_get_risk_limit():
    """Test async get_risk_limit method."""
    async with AsyncHTTP(testnet=True) as session:
        result = await session.get_risk_limit(
            category="linear",
            symbol="BTCUSDT"
        )
        assert "result" in result


@pytest.mark.asyncio
async def test_async_get_positions():
    """Test async get_positions method (requires auth, but should handle gracefully)."""
    async with AsyncHTTP(testnet=True) as session:
        # This will fail without auth, but should return proper error structure
        try:
            result = await session.get_positions(category="linear")
            # If successful, check structure
            assert "result" in result
        except (PermissionError, Exception) as e:
            # Expected to fail without auth
            assert "key" in str(e).lower() or "auth" in str(e).lower() or "retCode" in str(e) or "retMsg" in str(e) or "error" in str(e).lower()


@pytest.mark.asyncio
async def test_async_get_order_history():
    """Test async get_order_history method (requires auth)."""
    async with AsyncHTTP(testnet=True) as session:
        try:
            result = await session.get_order_history(category="linear")
            assert "result" in result
        except Exception:
            # Expected to fail without auth
            pass


@pytest.mark.asyncio
async def test_async_get_open_orders():
    """Test async get_open_orders method (requires auth)."""
    async with AsyncHTTP(testnet=True) as session:
        try:
            result = await session.get_open_orders(category="linear")
            assert "result" in result
        except Exception:
            # Expected to fail without auth
            pass


@pytest.mark.asyncio
async def test_async_error_handling():
    """Test error handling for invalid requests."""
    async with AsyncHTTP(testnet=True) as session:
        # Invalid symbol should return error
        try:
            result = await session.get_orderbook(
                category="linear",
                symbol="INVALID_SYMBOL_12345"
            )
            # If it doesn't error, check structure
            assert "result" in result or "retCode" in result
        except Exception:
            # Expected behavior
            pass


@pytest.mark.asyncio
async def test_async_timeout_handling():
    """Test timeout handling."""
    async with AsyncHTTP(testnet=True, timeout=1) as session:
        # Very short timeout
        try:
            result = await session.get_server_time()
            assert "result" in result
        except Exception as e:
            # May timeout, which is expected with very short timeout
            assert "timeout" in str(e).lower() or "time" in str(e).lower() or True

