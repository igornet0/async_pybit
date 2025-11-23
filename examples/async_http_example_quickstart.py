"""
Quickstart example for async HTTP API usage.

This example demonstrates basic usage of the async HTTP API.
"""
import asyncio
from pybit.unified_trading import AsyncHTTP


async def main():
    # Create async HTTP session using context manager
    async with AsyncHTTP(testnet=True) as session:
        # Get server time
        print("Getting server time...")
        server_time = await session.get_server_time()
        print(f"Server time: {server_time}\n")

        # Get orderbook
        print("Getting orderbook...")
        orderbook = await session.get_orderbook(
            category="linear",
            symbol="BTCUSDT"
        )
        print(f"Orderbook: {orderbook}\n")

        # Get tickers
        print("Getting tickers...")
        tickers = await session.get_tickers(category="linear", symbol="BTCUSDT")
        print(f"Tickers: {tickers}\n")

        # Example: Parallel requests using asyncio.gather
        print("Making parallel requests...")
        results = await asyncio.gather(
            session.get_orderbook(category="linear", symbol="BTCUSDT"),
            session.get_tickers(category="linear", symbol="BTCUSDT"),
            session.get_kline(
                category="linear",
                symbol="BTCUSDT",
                interval="1",
                limit=10
            ),
        )
        orderbook_result, tickers_result, kline_result = results
        print(f"Orderbook price: {orderbook_result['result']['b'][0][0]}")
        print(f"Ticker price: {tickers_result['result']['list'][0]['lastPrice']}")
        print(f"Kline count: {len(kline_result['result']['list'])}")


if __name__ == "__main__":
    asyncio.run(main())

