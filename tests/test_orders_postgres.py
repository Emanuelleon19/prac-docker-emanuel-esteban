import os
import unittest
from uuid import uuid4

from src.models import OrderCreate
from src.services.orders import IdempotencyConflictError, OrdersService


DATABASE_URL = os.getenv("DATABASE_URL")


@unittest.skipUnless(DATABASE_URL, "Configure DATABASE_URL para probar PostgreSQL")
class PostgreSQLOrdersTests(unittest.TestCase):
    def setUp(self):
        self.first_instance = OrdersService(DATABASE_URL)
        self.idempotency_key = f"postgres-test-{uuid4()}"
        self.request = OrderCreate(
            product="Cafe de prueba", quantity=2, unit_price="3.50"
        )

    def test_order_and_idempotency_survive_new_service_instance(self):
        created = self.first_instance.create_order(self.request, self.idempotency_key)
        second_instance = OrdersService(DATABASE_URL)
        found = second_instance.get_order(created.id)
        repeated = second_instance.create_order(self.request, self.idempotency_key)
        self.assertEqual(found.id, created.id)
        self.assertEqual(repeated.id, created.id)

    def test_reusing_key_with_different_content_conflicts(self):
        self.first_instance.create_order(self.request, self.idempotency_key)
        second_instance = OrdersService(DATABASE_URL)
        changed = OrderCreate(product="Te de prueba", quantity=1, unit_price="2.00")
        with self.assertRaises(IdempotencyConflictError):
            second_instance.create_order(changed, self.idempotency_key)
