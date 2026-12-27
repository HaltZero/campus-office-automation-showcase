"""Standard-library unit tests for supply_claim_demo."""

import sqlite3
import unittest

from supply_claim_demo import (
    IdempotencyConflictError,
    InsufficientStockError,
    claim_supply,
    get_stock,
    init_db,
    seed_supply,
)


class SupplyClaimDemoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        init_db(self.conn)
        seed_supply(self.conn, "NOTEBOOK-A5", "A5 Notebook (Synthetic)", 5)
        seed_supply(self.conn, "MARKER-BLUE", "Blue Marker (Synthetic)", 2)

    def tearDown(self) -> None:
        self.conn.close()

    def test_normal_claim_deducts_stock_once(self) -> None:
        result = claim_supply(
            self.conn,
            idempotency_key="k-1",
            requester_id="demo-user-1",
            item_code="NOTEBOOK-A5",
            quantity=2,
        )
        self.assertFalse(result.replayed)
        self.assertEqual(result.status, "approved")
        self.assertEqual(result.remaining_stock, 3)
        self.assertEqual(get_stock(self.conn, "NOTEBOOK-A5"), 3)

    def test_duplicate_retry_replays_without_double_deduction(self) -> None:
        first = claim_supply(
            self.conn,
            idempotency_key="k-dup",
            requester_id="demo-user-1",
            item_code="NOTEBOOK-A5",
            quantity=3,
        )
        second = claim_supply(
            self.conn,
            idempotency_key="k-dup",
            requester_id="demo-user-1",
            item_code="NOTEBOOK-A5",
            quantity=3,
        )
        self.assertEqual(second.claim_id, first.claim_id)
        self.assertTrue(second.replayed)
        self.assertEqual(second.remaining_stock, 2)
        self.assertEqual(get_stock(self.conn, "NOTEBOOK-A5"), 2)
        count = self.conn.execute("SELECT COUNT(*) FROM claim_requests").fetchone()[0]
        self.assertEqual(count, 1)

    def test_conflicting_idempotency_key_raises_without_mutation(self) -> None:
        claim_supply(
            self.conn,
            idempotency_key="k-conflict",
            requester_id="demo-user-1",
            item_code="NOTEBOOK-A5",
            quantity=2,
        )
        for bad_kwargs in (
            {"requester_id": "demo-user-1", "item_code": "NOTEBOOK-A5", "quantity": 1},
            {"requester_id": "demo-user-2", "item_code": "NOTEBOOK-A5", "quantity": 2},
            {"requester_id": "demo-user-1", "item_code": "MARKER-BLUE", "quantity": 2},
        ):
            with self.assertRaises(IdempotencyConflictError):
                claim_supply(self.conn, idempotency_key="k-conflict", **bad_kwargs)
        self.assertEqual(get_stock(self.conn, "NOTEBOOK-A5"), 3)
        self.assertEqual(get_stock(self.conn, "MARKER-BLUE"), 2)

    def test_insufficient_stock_rolls_back_cleanly(self) -> None:
        with self.assertRaises(InsufficientStockError):
            claim_supply(
                self.conn,
                idempotency_key="k-too-many",
                requester_id="demo-user-1",
                item_code="MARKER-BLUE",
                quantity=3,
            )
        self.assertEqual(get_stock(self.conn, "MARKER-BLUE"), 2)
        count = self.conn.execute("SELECT COUNT(*) FROM claim_requests").fetchone()[0]
        self.assertEqual(count, 0)

    def test_exact_depletion_then_retry_succeeds_while_new_key_fails(self) -> None:
        first = claim_supply(
            self.conn,
            idempotency_key="k-all",
            requester_id="demo-user-1",
            item_code="MARKER-BLUE",
            quantity=2,
        )
        self.assertEqual(first.remaining_stock, 0)
        self.assertEqual(get_stock(self.conn, "MARKER-BLUE"), 0)

        retry = claim_supply(
            self.conn,
            idempotency_key="k-all",
            requester_id="demo-user-1",
            item_code="MARKER-BLUE",
            quantity=2,
        )
        self.assertTrue(retry.replayed)
        self.assertEqual(retry.claim_id, first.claim_id)
        self.assertEqual(get_stock(self.conn, "MARKER-BLUE"), 0)

        with self.assertRaises(InsufficientStockError):
            claim_supply(
                self.conn,
                idempotency_key="k-extra",
                requester_id="demo-user-2",
                item_code="MARKER-BLUE",
                quantity=1,
            )

    def test_invalid_inputs_and_unknown_item(self) -> None:
        for bad_qty in (0, -1, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                claim_supply(
                    self.conn,
                    idempotency_key="k-bad-qty",
                    requester_id="demo-user-1",
                    item_code="NOTEBOOK-A5",
                    quantity=bad_qty,  # type: ignore[arg-type]
                )
        with self.assertRaises(ValueError):
            claim_supply(
                self.conn,
                idempotency_key="  ",
                requester_id="demo-user-1",
                item_code="NOTEBOOK-A5",
                quantity=1,
            )
        with self.assertRaises(LookupError):
            claim_supply(
                self.conn,
                idempotency_key="k-missing",
                requester_id="demo-user-1",
                item_code="UNKNOWN-ITEM",
                quantity=1,
            )


if __name__ == "__main__":
    unittest.main()
