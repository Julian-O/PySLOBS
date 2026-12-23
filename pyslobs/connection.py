import asyncio
import json
import logging
import threading
import time
from typing import Any

from websocket import (
    create_connection,
    WebSocketTimeoutException,
    WebSocketException,
)

from .config import ConnectionConfig, config_from_ini
from .pubsubhub import CLOSED, PubSubHub, SubscriptionPreferences


class AuthenticationFailure(Exception):
    pass


class ProtocolError(Exception):
    pass


class BusyError(ProtocolError):
    """
    Streamlabs Desktop refused a request because it was busy, e.g. loading
    or switching a scene collection. The request was not carried out; it
    can be tried again later.
    """


class ConnectionClosedError(ProtocolError):
    """
    The connection to Streamlabs Desktop is closed or was lost. Nothing more
    will work on this connection; the client can connect again.
    """


# Notify command callbacks when the connection closes, so a waiting command
# fails at once instead of waiting for TIMEOUT.
_NOTIFY_ON_CLOSE = SubscriptionPreferences(notify_on_close=True)


def _closed_error():
    return ConnectionClosedError("Connection closed while waiting for a reply.")


# JSON-RPC error code Streamlabs Desktop uses for "API server is busy".
# (Streamlabs source: app/services/api/tcp-server/tcp-server.ts,
# onRequestHandler.)
_BUSY_ERROR_CODE = -32603


def _is_busy_error(message) -> bool:
    error = message.get("error")
    return (
        message.get("id") is None
        and isinstance(error, dict)
        and error.get("code") == _BUSY_ERROR_CODE
    )


class _SlobsWebSocket:
    """
    _SlobsWebSocket is a class internal to the API. It is not used by
    a client.

    It is responsible for:
        Maintaining the websocket instance.
        Authentication.
        Sending and receiving low_level messages.
        Formatting a JSONRPC message.

    It does NOT use asyncio.
    """

    logger = logging.getLogger("slobsapi._SlobsWebSocket")

    def __init__(self, connection_config: ConnectionConfig, on_close=None):

        self.url = (
            f"ws://{connection_config.domain}:{connection_config.port}/api/websocket"
        )
        self.token = connection_config.token
        self._on_close = on_close
        try:
            self.socket = create_connection(self.url, timeout=20)
        except ConnectionRefusedError as e:
            raise ProtocolError(
                "Couldn't connect. Is StreamLabs Desktop running? %s" % e
            )
        self._authenticate()

    def is_alive(self) -> bool:
        return bool(self.socket)

    def send_message(self, id_, method, params) -> None:
        message_json = json.dumps(self._build_params_dict(id_, method, params))
        self.logger.debug("Sending:  %s", message_json)
        self.socket.send(message_json)

    def receive_message(self):
        while self.socket:
            try:
                raw_message = self.socket.recv()
                self.logger.debug("Received: %s", raw_message)
                if not raw_message:
                    break
                else:
                    try:
                        result = json.loads(raw_message)
                    except json.JSONDecodeError as json_error:
                        raise ProtocolError("%s from %s" % (json_error, raw_message))
                    except TypeError as type_error:
                        raise ProtocolError(type_error)
                    return result
            except WebSocketTimeoutException as e:
                self.logger.debug("Retrying after timeout (%s).", e)
            except WebSocketException as e:
                if self.socket and self.socket.connected:
                    self.logger.warning("Websocket failure: (%s). Shutting down.", e)
                    self.close()
                else:
                    self.logger.debug("Websocket closed. Shutting down")
            except OSError as e:
                if self.socket and self.socket.connected:
                    self.logger.warning("OSError received. Retrying: %s", e)
                    time.sleep(1)  # To prevent busy-loop
                else:
                    self.logger.debug("Socket closed. Shutting down")

        self.close()
        return None

    def close(self) -> None:
        if self.socket:
            self.socket.close()
            self.socket = None
            if self._on_close:
                self._on_close()

    def _authenticate(self) -> None:
        message_id = "auth_request"
        self.send_message(
            id_=message_id,
            method="auth",
            params=dict(resource="TcpServerService", args=[self.token]),
        )
        response = self.receive_message()
        # While busy, Streamlabs Desktop answers every request, including the
        # login, with an error that has no id. Retrying is left to the client.
        if response and _is_busy_error(response):
            raise BusyError(
                "Streamlabs Desktop is busy (e.g. an item is being dragged in "
                "its editor); try connecting again later. %s" % response["error"]
            )
        if response["id"] != message_id:
            raise ProtocolError("Response id mismatch: %s" % response)
        if "result" not in response or response["result"] is not True:
            raise AuthenticationFailure("%s" % response)

    @staticmethod
    def _build_params_dict(id_, method, params):
        request = {
            "jsonrpc": "2.0",
            "id": id_,
            "method": method,
            "params": params,
        }
        return request


# noinspection PyBroadException
class SlobsConnection:
    """
    SlobsConnection is responsible for:
        Maintaining a SlobsWebsocket
        Assigning unique message ids to messages.
        Allowing users to subscribe to
            single replies
            ongoing resources
        Actively receiving responses
        Some sort of quit.
        Handling the transition from sync to async.

    Note: client must run the background_processing co-routine

    Shutdown behaviour:
        background_processing will clean-up and quit if:
            - the socket is closed (including by remote end)
            - an unrecoverable message is received from the remote end
            - an unexpected exception is caught
        The exact reason is logged.

        The close() method will close the socket, triggering
        background_processing to clean up.

        Accessing the methods after clean-up will result in a ProtocolError
        exception.

    """

    logger = logging.getLogger("slobsapi.SlobsConnection")

    TIMEOUT: float | None = 5
    # Number of seconds a command has to get a response before raising a
    # Timeout exception.
    # Keeping the value low makes the system more responsive to failed
    # connections. In practice, 5 seconds in plenty, but there are edge cases
    # (e.g. hundreds of scenes) where StreamLabs does take longer, and this
    # needs to be increased.

    def __init__(self, connection_config: ConnectionConfig | None = None):

        connection_config = connection_config or config_from_ini()
        if not connection_config:
            raise ProtocolError("Connection not configured.")

        self.websocket = _SlobsWebSocket(connection_config, on_close=None)

        self.hub = PubSubHub()

        # Ids of requests sent but not yet answered, oldest first. Streamlabs
        # Desktop answers requests one at a time, in the order they arrive.
        # An error without an id answers the oldest of these. Commands that
        # time out stay here: their answer may still come, and removing them
        # would put the matching out of step.
        self._unanswered_ids: dict[int, None] = {}
        self._unanswered_lock = threading.Lock()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        self.logger.debug("SlobsConnection closing; out of scope.")
        self.close()

    def is_alive(self):
        return bool(self.websocket) and self.websocket.is_alive()

    async def _send(self, method, params):
        """
        Send message (in separate thread, so blocking doesn't hold up other
        coroutines) and wait for it to be sent.
        Returns the message_id used.
        """
        if not self.is_alive():
            raise ConnectionClosedError(
                # Unexpected? Check the debug log for what triggered the closure.
                "SlobsConnection is closed."
            )
        message_id = _message_id_factory.next()
        websocket = self.websocket

        def send():
            # Record and send under one lock, so the recorded order is the
            # order on the wire, even when several commands send at once.
            with self._unanswered_lock:
                self._unanswered_ids[message_id] = None
                try:
                    websocket.send_message(message_id, method, params)
                except BaseException:
                    del self._unanswered_ids[message_id]
                    raise

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, send)
        return message_id

    def _mark_answered(self, message_id) -> None:
        with self._unanswered_lock:
            self._unanswered_ids.pop(message_id, None)

    def _take_oldest_unanswered(self):
        with self._unanswered_lock:
            if not self._unanswered_ids:
                return None
            oldest = next(iter(self._unanswered_ids))
            del self._unanswered_ids[oldest]
            return oldest

    async def _dispatch_error_without_id(self, message) -> None:
        """
        An error with no id answers the oldest unanswered request (see
        _unanswered_ids): fail that request, and keep receiving.
        """
        if _is_busy_error(message):
            error = BusyError(
                "Streamlabs Desktop is busy (e.g. loading a scene collection); "
                "the request was not carried out. Try again later. %s"
                % message["error"]
            )
        else:
            error = ProtocolError(message["error"])
        message_id = self._take_oldest_unanswered()
        if message_id is None:
            self.logger.error(
                "Error from Streamlabs Desktop for no request: %r", message
            )
            return
        self.logger.warning(
            "Error from Streamlabs Desktop, matched to request %s: %r",
            message_id,
            message,
        )
        await self.hub.publish(key=message_id, message=error)

    async def _receive_message(self):
        """
        Wait for received message (in separate thread).
        """
        if self.websocket:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(None, self.websocket.receive_message)
        return None

    async def _receive_and_dispatch(self):
        """
        Keep receiving messages and passing them on to the relevant queue
        for the consumers to pick up.

        This needs to be awaited to keep messages pumping.
        """
        try:
            while self.websocket and self.websocket.is_alive():
                try:
                    message = await self._receive_message()

                    if message:
                        if "id" in message and message["id"] is not None:
                            # This is a response to an explicit request.
                            key = message["id"]
                            self._mark_answered(key)
                            await self.hub.publish(key=key, message=message)
                        elif "error" in message:
                            # An error that doesn't say which request it
                            # answers, e.g. "API server is busy".
                            await self._dispatch_error_without_id(message)
                        elif "result" in message:
                            # This is a response to a subscription, or the
                            # outcome of a promise.
                            result = message["result"]
                            key = result["resourceId"]
                            data = result.get("data", None)
                            if result.get("emitter") == "PROMISE" and result.get(
                                "isRejected"
                            ):
                                # Streamlabs reports a failed promise with
                                # isRejected; the data holds the error details,
                                # not a result.
                                if isinstance(data, dict) and "error" in data:
                                    data = ProtocolError(data["error"])
                                else:
                                    data = ProtocolError("Promise rejected: %r" % data)
                            await self.hub.publish(key=key, message=data)
                        else:
                            raise ProtocolError(
                                "Message from StreamLabs Desktop should "
                                "include `id` or `result`: %r" % message
                            )
                except AttributeError:
                    if not self.hub:
                        # Connection was closed mid-receive.
                        break
                    raise
            self.logger.debug(
                "_receive_and_dispatch terminating because socket was closed"
            )
        except Exception:
            self.logger.exception("_receive_and_dispatch failing.")
            raise
        finally:
            await self._clean_up()

        self.logger.debug("_receive_and_dispatch terminated cleanly.")

    # Give a nicer name for clients that don't need the details.
    background_processing = _receive_and_dispatch

    async def command(self, method, params):
        """
        Send a command that expects a response.
        Wait for result. If the result returns a promise, wait for the promise.
        """
        self.logger.debug("Command being sent: %s(%s)", method, params)
        message_id = await self._send(method, params)
        final_response_queue = asyncio.Queue()  # Callback will push the response here.

        async def callback(key, value):
            try:
                await self._command_accept_result_of_promise(
                    key, value, final_response_queue
                )
            except Exception:
                self.logger.exception("command.callback has failed!")

        assert asyncio.iscoroutinefunction(callback)
        if not self.hub:
            raise ConnectionClosedError("Connection already closed.")
        await self.hub.subscribe(
            key=message_id,
            callback_coroutine=callback,
            subscription_preferences=_NOTIFY_ON_CLOSE,
        )
        try:
            # Only wait for TIMEOUT seconds, else raise TimeoutError
            response = await asyncio.wait_for(
                final_response_queue.get(), timeout=self.TIMEOUT
            )
        finally:
            if self.hub:
                await self.hub.unsubscribe(key=message_id, callback_coroutine=callback)

        if isinstance(response, Exception):
            raise response
        else:
            return response

    async def _command_accept_result_of_promise(self, _, response, queue):
        try:
            if response is CLOSED:
                await queue.put(_closed_error())
                return

            if isinstance(response, Exception):
                # Already turned into an error, e.g. a BusyError.
                await queue.put(response)
                return

            if "error" in response:
                await queue.put(ProtocolError(response["error"]))
                return

            if "result" not in response:
                await queue.put(ProtocolError("No result found: %s" % response))
                return

            result = response["result"]

            if isinstance(result, dict) and result.get("emitter", "NA") == "PROMISE":
                # Server is informing that the result may be some time.
                # It will come as an event.
                key = result["resourceId"]
                response_as_event_queue = asyncio.Queue()

                async def callback(k, v):
                    try:
                        await self._command_accept_event_as_response(
                            k, v, response_as_event_queue
                        )
                    except Exception:
                        self.logger.exception(
                            "_command_accept_result_of_promise.callback has failed!"
                        )

                if not self.hub:
                    await queue.put(_closed_error())
                    return
                await self.hub.subscribe(
                    key, callback, subscription_preferences=_NOTIFY_ON_CLOSE
                )
                try:
                    response = await asyncio.wait_for(
                        response_as_event_queue.get(), timeout=self.TIMEOUT
                    )
                finally:
                    if self.hub:
                        await self.hub.unsubscribe(key, callback)
                await queue.put(response)
            else:
                await queue.put(result)
        except Exception:
            self.logger.exception("_command_accept_result_of_promise has failed!")

    async def _command_accept_event_as_response(self, _, response, queue) -> None:
        try:
            if response is CLOSED:
                response = _closed_error()
            await queue.put(response)
        except Exception:
            self.logger.exception("_command_accept_event_as_response has failed!")

    async def subscribe(
        self,
        method,
        params,
        callback_coroutine,
        subscription_preferences=SubscriptionPreferences(),
    ) -> Any:
        """
        Send a command that subscribes to events.
        Wait for result. The result should include resource_id.
        Return the resource_id, and continue to have callback_coroutine called as the
        events trigger.
        """

        # Command may be unnecessary if there is already a subscription, but we don't
        # know the resource_id here until we ask.
        response = await self.command(method, params)
        if not isinstance(response, dict) or response.get("_type") != "SUBSCRIPTION":
            raise ProtocolError("Badly formed subscription response: %s" % response)
        try:
            resource_id = response["resourceId"]
        except KeyError:
            raise ProtocolError("Badly formed subscription response: %s" % response)

        if not self.hub:
            raise ConnectionClosedError("Connection already closed.")
        await self.hub.subscribe(
            key=resource_id,
            callback_coroutine=callback_coroutine,
            subscription_preferences=subscription_preferences,
        )
        return resource_id

    async def unsubscribe(self, resource_id, callback_coroutine) -> None:
        """
        Send a command that unsubscribes to events (resource should be provided
        in params dict).
        Also, unhook callback_coroutine from hub.
        """

        if not self.hub:
            raise ConnectionClosedError("Connection already closed.")
        await self.hub.unsubscribe(
            key=resource_id, callback_coroutine=callback_coroutine
        )
        # Only tell server if no-one else is interested.
        if not self.hub.has_subscribers(resource_id):
            response = await self.command("unsubscribe", {"resource": resource_id})
            if not response:
                raise ProtocolError("Unsubscribe failed.")

    async def _clean_up(self):
        if self.websocket:
            socket_to_close = self.websocket
            self.websocket = None  # So we don't recurse.
            socket_to_close.close()

        if self.hub:
            await self.hub.close()
            self.hub = None

    def close(self):
        self.logger.debug("Request to close SlobsConnection.")
        if self.websocket:
            # This will trigger the _receive_and_dispatch thread to clean up.
            self.websocket.close()
            self.websocket = None


class _MessageIdFactory:
    def __init__(self):
        self._message_id = 0

    def next(self):
        self._message_id += 1
        return self._message_id


_message_id_factory = _MessageIdFactory()
