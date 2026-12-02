"""Domain event envelope and event buses (in-memory for tests/local, RabbitMQ for real)."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import BaseModel, Field

from suraksha_common.logging import correlation_id_var

logger = logging.getLogger(__name__)
EXCHANGE = "surakshahub.events"


class Event(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    producer: str
    correlation_id: str | None = None
    data: dict[str, Any]


EventHandler = Callable[[Event], None]


class EventBus(Protocol):
    def publish(self, event_type: str, data: dict[str, Any]) -> Event: ...
    def subscribe(self, event_type: str, handler: EventHandler) -> None: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...


def _build_event(producer: str, event_type: str, data: dict[str, Any]) -> Event:
    event = Event(
        event_type=event_type,
        producer=producer,
        correlation_id=correlation_id_var.get(),
        data=data,
    )
    # Round-trip through JSON so in-memory delivery behaves exactly like the wire format.
    return Event.model_validate_json(event.model_dump_json())


def dispatch(event: Event, handler: EventHandler) -> None:
    token = correlation_id_var.set(event.correlation_id)
    try:
        handler(event)
    finally:
        correlation_id_var.reset(token)


class InMemoryEventBus:
    """Synchronous, single-process bus. Records everything published for assertions."""

    def __init__(self, producer: str) -> None:
        self.producer = producer
        self.published: list[Event] = []
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def publish(self, event_type: str, data: dict[str, Any]) -> Event:
        event = _build_event(self.producer, event_type, data)
        self.published.append(event)
        self.deliver(event)
        return event

    def deliver(self, event: Event) -> None:
        for handler in self._handlers.get(event.event_type, []):
            dispatch(event, handler)

    def inject(self, event_type: str, data: dict[str, Any], producer: str = "test") -> Event:
        """Simulate an event arriving from another service."""
        event = _build_event(producer, event_type, data)
        self.deliver(event)
        return event

    def of_type(self, event_type: str) -> list[Event]:
        return [e for e in self.published if e.event_type == event_type]

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None


def _declare_exchange(channel: Any) -> None:
    from pika.exchange_type import ExchangeType  # noqa: PLC0415

    channel.exchange_declare(EXCHANGE, exchange_type=ExchangeType.topic, durable=True)


class RabbitMQEventBus:
    """Topic-exchange bus (pika). Publishing is synchronous; consuming runs in a thread."""

    def __init__(self, url: str, producer: str, queue_name: str) -> None:
        self.url = url
        self.producer = producer
        self.queue_name = queue_name
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._publish_lock = threading.Lock()
        self._publish_conn: Any = None
        self._publish_channel: Any = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _params(self) -> Any:
        import pika  # noqa: PLC0415 - optional at import time for tests

        params = pika.URLParameters(self.url)
        params.heartbeat = 30
        params.blocked_connection_timeout = 10
        return params

    def _ensure_publish_channel(self) -> Any:
        import pika  # noqa: PLC0415

        if self._publish_channel is None or self._publish_channel.is_closed:
            self._publish_conn = pika.BlockingConnection(self._params())
            self._publish_channel = self._publish_conn.channel()
            _declare_exchange(self._publish_channel)
            self._publish_channel.confirm_delivery()
        return self._publish_channel

    def publish(self, event_type: str, data: dict[str, Any]) -> Event:
        import pika  # noqa: PLC0415

        event = _build_event(self.producer, event_type, data)
        body = event.model_dump_json().encode()
        props = pika.BasicProperties(
            content_type="application/json", delivery_mode=2, message_id=event.event_id
        )
        with self._publish_lock:
            for attempt in range(3):
                try:
                    channel = self._ensure_publish_channel()
                    channel.basic_publish(EXCHANGE, event_type, body, properties=props)
                    logger.info("event published", extra={"event_type": event_type})
                    return event
                except Exception:
                    logger.warning("publish failed, retrying", extra={"attempt": attempt + 1})
                    self._publish_channel = None
                    time.sleep(0.2 * (2**attempt))
        logger.error("event publish failed permanently", extra={"event_type": event_type})
        return event

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    def start(self) -> None:
        if not self._handlers:
            return
        self._thread = threading.Thread(target=self._consume_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _on_message(self, channel: Any, method: Any, _props: Any, body: bytes) -> None:
        try:
            event = Event.model_validate_json(body)
            for handler in self._handlers.get(event.event_type, []):
                dispatch(event, handler)
            channel.basic_ack(method.delivery_tag)
        except Exception:
            logger.exception("event handling failed; message rejected")
            channel.basic_nack(method.delivery_tag, requeue=False)

    def _consume_forever(self) -> None:
        import pika  # noqa: PLC0415

        backoff = 1.0
        while not self._stop.is_set():
            try:
                conn = pika.BlockingConnection(self._params())
                channel = conn.channel()
                _declare_exchange(channel)
                channel.queue_declare(self.queue_name, durable=True)
                for event_type in self._handlers:
                    channel.queue_bind(self.queue_name, EXCHANGE, routing_key=event_type)
                channel.basic_qos(prefetch_count=10)
                channel.basic_consume(self.queue_name, self._on_message)
                logger.info("event consumer started", extra={"queue": self.queue_name})
                backoff = 1.0
                while not self._stop.is_set():
                    conn.process_data_events(time_limit=1)
                conn.close()
            except Exception:
                logger.exception("event consumer connection lost; reconnecting")
                time.sleep(backoff)
                backoff = min(backoff * 2, 30.0)
