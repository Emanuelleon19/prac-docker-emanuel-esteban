import hashlib
import json
import os
import secrets
import string
from decimal import Decimal
from threading import Lock

import psycopg
from psycopg.rows import dict_row

from src.models import Order, OrderCreate, OrderStatus


class IdempotencyConflictError(Exception):
    """Raised when an idempotency key is reused for a different request."""


class OrdersService:
    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = database_url or os.getenv("DATABASE_URL")
        self._orders: dict[str, Order] = {}
        self._idempotency_keys: dict[str, tuple[str, str]] = {}
        self._lock = Lock()
        if self.database_url:
            self.initialize()

    def initialize(self) -> None:
        with psycopg.connect(self.database_url) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS orders (
                    id VARCHAR(8) PRIMARY KEY,
                    product VARCHAR(200) NOT NULL,
                    quantity INTEGER NOT NULL CHECK (quantity > 0),
                    unit_price NUMERIC(10, 2) NOT NULL,
                    total NUMERIC(12, 2) NOT NULL,
                    status VARCHAR(16) NOT NULL,
                    idempotency_key VARCHAR(255) NOT NULL UNIQUE,
                    request_hash CHAR(64) NOT NULL
                )"""
            )

    def create_order(self, order_data: OrderCreate, idempotency_key: str) -> Order:
        fingerprint = self._fingerprint(order_data)
        if not self.database_url:
            with self._lock:
                previous = self._idempotency_keys.get(idempotency_key)
                if previous is not None:
                    previous_fingerprint, order_id = previous
                    if previous_fingerprint != fingerprint:
                        raise IdempotencyConflictError
                    return self._orders[order_id]
                order = self._new_order(order_data)
                self._orders[order.id] = order
                self._idempotency_keys[idempotency_key] = (fingerprint, order.id)
                return order

        order = self._new_order(order_data)
        with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
            previous = connection.execute(
                "SELECT * FROM orders WHERE idempotency_key = %s",
                (idempotency_key,),
            ).fetchone()
            if previous:
                if previous["request_hash"].strip() != fingerprint:
                    raise IdempotencyConflictError
                return self._from_row(previous)
            try:
                row = connection.execute(
                    """INSERT INTO orders
                    (id, product, quantity, unit_price, total, status,
                     idempotency_key, request_hash)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *""",
                    (order.id, order.product, order.quantity, order.unit_price,
                     order.total, order.status.value, idempotency_key, fingerprint),
                ).fetchone()
            except psycopg.errors.UniqueViolation:
                row = connection.execute(
                    "SELECT * FROM orders WHERE idempotency_key = %s",
                    (idempotency_key,),
                ).fetchone()
                if row["request_hash"].strip() != fingerprint:
                    raise IdempotencyConflictError
            return self._from_row(row)

    def list_orders(self) -> list[Order]:
        if not self.database_url:
            with self._lock:
                return list(self._orders.values())
        with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
            return [self._from_row(row) for row in connection.execute(
                "SELECT * FROM orders ORDER BY id"
            ).fetchall()]

    def get_order(self, order_id: str) -> Order | None:
        if not self.database_url:
            with self._lock:
                return self._orders.get(order_id)
        with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
            row = connection.execute(
                "SELECT * FROM orders WHERE id = %s", (order_id,)
            ).fetchone()
            return self._from_row(row) if row else None

    def update_status(self, order_id: str, new_status: OrderStatus) -> Order | None:
        if not self.database_url:
            with self._lock:
                order = self._orders.get(order_id)
                if order is None:
                    return None
                updated = order.model_copy(update={"status": new_status})
                self._orders[order_id] = updated
                return updated
        with psycopg.connect(self.database_url, row_factory=dict_row) as connection:
            row = connection.execute(
                "UPDATE orders SET status = %s WHERE id = %s RETURNING *",
                (new_status.value, order_id),
            ).fetchone()
            return self._from_row(row) if row else None

    @staticmethod
    def _fingerprint(order_data: OrderCreate) -> str:
        payload = json.dumps({
            "product": order_data.product,
            "quantity": order_data.quantity,
            "unit_price": format(order_data.unit_price, ".2f"),
        }, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _from_row(row: dict) -> Order:
        return Order(
            id=row["id"], product=row["product"], quantity=row["quantity"],
            unit_price=Decimal(row["unit_price"]), total=Decimal(row["total"]),
            status=OrderStatus(row["status"]),
        )

    @staticmethod
    def _new_order(order_data: OrderCreate) -> Order:
        alphabet = string.ascii_letters + string.digits
        order_id = "".join(secrets.choice(alphabet) for _ in range(8))
        return Order(
            id=order_id,
            total=Decimal(order_data.quantity) * order_data.unit_price,
            **order_data.model_dump(),
        )
