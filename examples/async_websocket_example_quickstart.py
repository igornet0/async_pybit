"""
Quickstart example for async WebSocket API usage.

This example demonstrates basic usage of the async WebSocket API.
"""
import asyncio
from pybit.unified_trading import AsyncWebSocket


async def handle_orderbook(message):
    """Handle orderbook messages."""
    print(f"Orderbook update: {message}")


async def handle_ticker(message):
    """Handle ticker messages."""
    print(f"Ticker update: {message}")


async def main():
    # Create async WebSocket session using context manager
    async with AsyncWebSocket(channel_type="linear", testnet=True) as ws:
        # Subscribe to orderbook
        print("Subscribing to orderbook...")
        await ws.orderbook_stream(
            depth=25,
            symbol="BTCUSDT",
            callback=handle_orderbook
        )
        
        # Subscribe to ticker
        print("Subscribing to ticker...")
        await ws.ticker_stream(
            symbol="BTCUSDT",
            callback=handle_ticker
        )
        
        # Keep connection alive for a few seconds
        print("Listening for messages (10 seconds)...")
        await asyncio.sleep(10)
        
        print("Closing connection...")


if __name__ == "__main__":
    asyncio.run(main())

