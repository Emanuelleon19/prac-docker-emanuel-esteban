import asyncio
import unittest
from unittest.mock import patch

from src import main
from src.models import Order, OrderStatus
from src.services.order_notifications import OrderNotifications


class SharedOrders:
    database_url = "postgresql://shared-data-test"

    def __init__(self):
        self.order = Order(
            id="TST00011", product="Cafe", quantity=1,
            unit_price="2.00", total="2.00", status=OrderStatus.PREPARING,
        )

    def get_order(self, order_id):
        if order_id != self.order.id:
            return None
        return self.order


class FakeWebSocket:
    def __init__(self):
        self.messages = []
        self.closed = False

    async def accept(self):
        pass

    async def send_json(self, payload):
        self.messages.append(payload)

    async def receive(self):
        await asyncio.Event().wait()

    async def close(self, **kwargs):
        self.closed = True


class WebSocketReplicasTests(unittest.IsolatedAsyncioTestCase):
    async def test_ready_from_other_replica_is_detected_in_shared_database(self):
        orders = SharedOrders()
        websocket = FakeWebSocket()
        notifications = OrderNotifications()
        with patch.object(main, "orders_service", orders), \
             patch.object(main, "order_notifications", notifications):
            handler = asyncio.create_task(main.watch_order(websocket, "TST00011"))
            await asyncio.sleep(0.05)
            self.assertEqual(websocket.messages[0]["status"], "PREPARING")

            orders.order = orders.order.model_copy(update={"status": OrderStatus.READY})
            await asyncio.wait_for(handler, timeout=2.5)

        self.assertTrue(websocket.closed)
        self.assertEqual(websocket.messages[-1]["type"], "order_ready")
        self.assertEqual(websocket.messages[-1]["status"], "READY")


if __name__ == "__main__":
    unittest.main()
