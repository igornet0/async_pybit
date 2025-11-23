import asyncio
import json
import logging
import copy
from uuid import uuid4
import websockets
from websockets.exceptions import ConnectionClosed, WebSocketException
from ._http_manager import generate_signature
from . import _helpers


logger = logging.getLogger(__name__)


SUBDOMAIN_TESTNET = "stream-testnet"
SUBDOMAIN_MAINNET = "stream"
DEMO_SUBDOMAIN_TESTNET = "stream-demo-testnet"
DEMO_SUBDOMAIN_MAINNET = "stream-demo"
DOMAIN_MAIN = "bybit"
DOMAIN_ALT = "bytick"
TLD_MAIN = "com"


class _AsyncWebSocketManager:
    def __init__(
        self,
        _callback_function,
        ws_name,
        testnet,
        tld="",
        domain="",
        demo=False,
        rsa_authentication=False,
        api_key=None,
        api_secret=None,
        ping_interval=20,
        ping_timeout=10,
        retries=10,
        restart_on_error=True,
        trace_logging=False,
        private_auth_expire=1,
    ):
        self.testnet = testnet
        self.domain = domain
        self.tld = tld
        self.rsa_authentication = rsa_authentication
        self.demo = demo
        # Set API keys.
        self.api_key = api_key
        self.api_secret = api_secret

        self.callback = _callback_function
        self.ws_name = ws_name
        if api_key:
            self.ws_name += " (Auth)"
        
        # Delta time for private auth expiration in seconds
        self.private_auth_expire = private_auth_expire

        # Setup the callback directory following the format:
        #   {
        #       "topic_name": function
        #   }
        self.callback_directory = {}

        # Record the subscriptions made so that we can resubscribe if the WSS
        # connection is broken.
        self.subscriptions = {}

        # Set ping settings.
        self.ping_interval = ping_interval
        self.ping_timeout = ping_timeout
        self.custom_ping_message = json.dumps({"op": "ping"})
        self.retries = retries

        # Other optional data handling settings.
        self.handle_error = restart_on_error

        # Set initial state, initialize dictionary and connect.
        self._reset()
        self.attempting_connection = False
        self.ws = None
        self._message_task = None
        self._ping_task = None
        self._loop = None

    async def _on_open(self):
        """
        Log WS open.
        """
        logger.debug(f"WebSocket {self.ws_name} opened.")

    async def _on_message(self, message):
        """
        Parse incoming messages.
        """
        message = json.loads(message)
        if self._is_custom_pong(message):
            return
        else:
            if asyncio.iscoroutinefunction(self.callback):
                await self.callback(message)
            else:
                self.callback(message)

    async def is_connected(self):
        """Check if WebSocket is connected."""
        return self.ws is not None and not self.ws.closed

    async def _connect(self, url):
        """
        Open websocket connection (async).
        """
        async def resubscribe_to_topics():
            if not self.subscriptions:
                return

            for req_id, subscription_message in self.subscriptions.items():
                await self.ws.send(subscription_message)

        self.attempting_connection = True

        # Set endpoint.
        subdomain = SUBDOMAIN_TESTNET if self.testnet else SUBDOMAIN_MAINNET
        domain = DOMAIN_MAIN if not self.domain else self.domain
        tld = TLD_MAIN if not self.tld else self.tld
        if self.demo:
            if self.testnet:
                subdomain = DEMO_SUBDOMAIN_TESTNET
            else:
                subdomain = DEMO_SUBDOMAIN_MAINNET
        self.endpoint = url.format(SUBDOMAIN=subdomain, DOMAIN=domain, TLD=tld)

        # Attempt to connect
        retries = self.retries
        infinitely_reconnect = retries == 0

        while (infinitely_reconnect or retries > 0) and not await self.is_connected():
            logger.info(f"WebSocket {self.ws_name} attempting connection...")
            try:
                self.ws = await websockets.connect(
                    self.endpoint,
                    ping_interval=self.ping_interval,
                    ping_timeout=self.ping_timeout,
                )
                await self._on_open()
                
                # Start message handler
                self._message_task = asyncio.create_task(self._message_handler())
                
                # Start ping task
                self._ping_task = asyncio.create_task(self._ping_handler())
                
                # Authenticate if needed
                if self.api_key and self.api_secret:
                    await self._auth()
                
                # Resubscribe to topics
                await resubscribe_to_topics()
                
                self.attempting_connection = False
                logger.info(f"WebSocket {self.ws_name} connected successfully.")
                break
                
            except (ConnectionClosed, WebSocketException, Exception) as e:
                logger.error(f"WebSocket {self.ws_name} connection failed: {e}")
                if not infinitely_reconnect:
                    retries -= 1
                if retries > 0 or infinitely_reconnect:
                    await asyncio.sleep(1)
                else:
                    raise

    async def _message_handler(self):
        """Handle incoming messages."""
        try:
            async for message in self.ws:
                await self._on_message(message)
        except ConnectionClosed:
            logger.debug(f"WebSocket {self.ws_name} connection closed.")
            await self._on_close()
            if self.handle_error and not self.exited:
                await self._reconnect()
        except Exception as e:
            await self._on_error(e)

    async def _ping_handler(self):
        """Send custom ping messages periodically."""
        await asyncio.sleep(self.ping_interval)
        while await self.is_connected():
            try:
                await self.ws.send(self.custom_ping_message)
                await asyncio.sleep(self.ping_interval)
            except Exception as e:
                logger.error(f"Error in ping handler: {e}")
                break

    async def _reconnect(self):
        """Reconnect WebSocket."""
        if not self.attempting_connection:
            self._reset()
            await self._connect(self.endpoint)

    async def _auth(self):
        """
        Authenticate websocket connection.
        """
        expires = _helpers.generate_timestamp() + (self.private_auth_expire * 1000)
        param_str = f"GET/realtime{expires}"

        signature = generate_signature(
            self.rsa_authentication, self.api_secret, param_str
        )

        # Authenticate with API.
        await self.ws.send(
            json.dumps(
                {"op": "auth", "args": [self.api_key, expires, signature]}
            )
        )

    async def _on_error(self, error):
        """
        Exit on errors and raise exception, or attempt reconnect.
        """
        error_type = type(error).__name__
        if error_type not in [
            "ConnectionClosed",
            "ConnectionResetError",
            "WebSocketException",
        ]:
            # Raises errors not related to websocket disconnection.
            await self.aclose()
            raise error

        if not self.exited:
            logger.error(
                f"WebSocket {self.ws_name} ({self.endpoint}) "
                f"encountered error: {error}."
            )
            await self.aclose()

        # Reconnect.
        if self.handle_error and not self.attempting_connection:
            await self._reconnect()

    async def _on_close(self):
        """
        Log WS close.
        """
        logger.debug(f"WebSocket {self.ws_name} closed.")

    @staticmethod
    def _is_custom_pong(message):
        """
        Referring to OPCODE_TEXT pongs from Bybit, not OPCODE_PONG.
        """
        if message.get("ret_msg") == "pong" or message.get("op") == "pong":
            return True

    def _reset(self):
        """
        Set state booleans and initialize dictionary.
        """
        self.exited = False
        self.auth = False
        self.data = {}

    async def aclose(self):
        """
        Closes the websocket connection (async).
        """
        if self._ping_task:
            self._ping_task.cancel()
        if self._message_task:
            self._message_task.cancel()
        if self.ws:
            await self.ws.close()
        self.exited = True

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.aclose()


class _V5AsyncWebSocketManager(_AsyncWebSocketManager):
    def __init__(self, ws_name, **kwargs):
        callback_function = (
            kwargs.pop("callback_function")
            if kwargs.get("callback_function")
            else self._handle_incoming_message
        )
        super().__init__(callback_function, ws_name, **kwargs)

        self.subscriptions = {}

        self.standard_private_topics = [
            "position",
            "execution",
            "order",
            "wallet",
            "greeks",
            "spread.order",
            "spread.execution",
        ]

        self.other_private_topics = [
            "execution.fast"
        ]

    async def subscribe(
        self,
        topic: str,
        callback,
        symbol: (str, list) = False
    ):
        def prepare_subscription_args(list_of_symbols):
            """
            Prepares the topic for subscription by formatting it with the
            desired symbols.
            """
            if topic in self.standard_private_topics:
                # private topics do not support filters
                return [topic]

            topics = []
            for single_symbol in list_of_symbols:
                topics.append(topic.format(symbol=single_symbol))
            return topics

        if type(symbol) == str:
            symbol = [symbol]

        subscription_args = prepare_subscription_args(symbol)
        self._check_callback_directory(subscription_args)

        req_id = str(uuid4())

        subscription_message = json.dumps(
            {"op": "subscribe", "req_id": req_id, "args": subscription_args}
        )
        
        # Wait until the connection is open before subscribing.
        while not await self.is_connected():
            await asyncio.sleep(0.1)
        
        await self.ws.send(subscription_message)
        self.subscriptions[req_id] = subscription_message
        for topic in subscription_args:
            self._set_callback(topic, callback)

    async def unsubscribe(self, topic: str):
        """
        Unsubscribe from a given topic.
        """
        sub = None
        for _, value in self.subscriptions.items():
            if topic in value:
                sub = value
                break

        if sub:
            unsub_message = json.loads(sub)
            unsub_message["op"] = "unsubscribe"
            await self.ws.send(json.dumps(unsub_message))
            logger.debug("Unsubscribe request sent for topic: %s", topic)
        else:
            logger.error("Couldn't find active subscription for topic: %s", topic)

    def get_subscription_topics(self):
        """
        Retrieve all subscribed topics.
        """
        topics = []
        for _, subscription_message in self.subscriptions.items():
            sub_data = json.loads(subscription_message)
            topics.extend(sub_data.get("args", []))
        return topics

    def _check_callback_directory(self, subscription_args):
        """
        Check if callback is already set for any of the subscription args.
        """
        for topic in subscription_args:
            if topic in self.callback_directory:
                logger.warning(
                    f"Callback for topic {topic} already exists. "
                    f"It will be overwritten."
                )

    def _set_callback(self, topic, callback_function):
        self.callback_directory[topic] = callback_function

    async def _handle_incoming_message(self, message):
        """
        Route incoming messages to appropriate callback functions.
        """
        topic = message.get("topic")
        if topic:
            callback = self.callback_directory.get(topic)
            if callback:
                if asyncio.iscoroutinefunction(callback):
                    await callback(message)
                else:
                    callback(message)
            else:
                logger.warning(f"No callback found for topic: {topic}")

