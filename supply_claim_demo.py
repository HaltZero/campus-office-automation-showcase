"""Standalone SQLite demo of idempotent office-supply claiming.

Uses Python standard library only (sqlite3 + dataclasses). Contains no course
source code, no deployment configuration, and no real office data.
"""

from dataclasses import dataclass
import sqlite3


class IdempotencyConflictError(ValueError):
    """Raised when an idempotency key is reused with a different request payload."""


class InsufficientStockError(RuntimeError):
    """Raised when current stock cannot satisfy the requested claim quantity."""


@dataclass(frozen=True)
class ClaimResult:
    """Result returned for both fresh claims and idempotent replays."""

    claim_id: int
    idempotency_key: str
    requester_id: str
    item_code: str
    quantity: int
    remaining_stock: int
    status: str
    replayed: bool


def init_db(conn: sqlite3.Connection) -> None:
    """Initialize schema with foreign keys and non-negative stock constraint."""
    conn.isolation_level = None
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS supplies (
            item_code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            stock INTEGER NOT NULL CHECK (stock >= 0)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS claim_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idempotency_key TEXT NOT NULL UNIQUE,
            requester_id TEXT NOT NULL,
            item_code TEXT NOT NULL REFERENCES supplies(item_code),
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            status TEXT NOT NULL,
            remaining_stock INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def seed_supply(conn: sqlite3.Connection, item_code: str, name: str, stock: int) -> None:
    """Insert or reset a synthetic supply item for testing/demo use."""
    if not item_code.strip() or not name.strip():
        raise ValueError("item_code and name must be non-empty.")
    if type(stock) is not int or stock < 0:
        raise ValueError("stock must be a non-negative integer.")
    conn.execute(
        """
        INSERT INTO supplies (item_code, name, stock)
        VALUES (?, ?, ?)
        ON CONFLICT(item_code) DO UPDATE SET name = excluded.name, stock = excluded.stock
        """,
        (item_code, name, stock),
    )


def get_stock(conn: sqlite3.Connection, item_code: str) -> int:
    """Return current stock for an item."""
    row = conn.execute(
        "SELECT stock FROM supplies WHERE item_code = ?", (item_code,)
    ).fetchone()
    if row is None:
        raise LookupError(f"Unknown supply item: {item_code}")
    return int(row[0])


def claim_supply(
    conn: sqlite3.Connection,
    *,
    idempotency_key: str,
    requester_id: str,
    item_code: str,
    quantity: int,
) -> ClaimResult:
    """Claim office supplies atomically with idempotent retry handling."""
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.strip()
        or not isinstance(requester_id, str)
        or not requester_id.strip()
        or not isinstance(item_code, str)
        or not item_code.strip()
    ):
        raise ValueError("idempotency_key, requester_id, and item_code must be non-empty.")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be a positive integer.")

    conn.execute("BEGIN IMMEDIATE")
    try:
        existing = conn.execute(
            """
            SELECT id, requester_id, item_code, quantity, status, remaining_stock
            FROM claim_requests
            WHERE idempotency_key = ?
            """,
            (idempotency_key,),
        ).fetchone()
        if existing is not None:
            claim_id, prev_req, prev_item, prev_qty, status, remaining = existing
            if (prev_req, prev_item, prev_qty) != (requester_id, item_code, quantity):
                conn.execute("ROLLBACK")
                raise IdempotencyConflictError(
                    f"Idempotency key '{idempotency_key}' was already used with a different payload."
                )
            conn.execute("COMMIT")
            return ClaimResult(
                claim_id=int(claim_id),
                idempotency_key=idempotency_key,
                requester_id=prev_req,
                item_code=prev_item,
                quantity=int(prev_qty),
                remaining_stock=int(remaining),
                status=status,
                replayed=True,
            )

        supply = conn.execute(
            "SELECT stock FROM supplies WHERE item_code = ?",
            (item_code,),
        ).fetchone()
        if supply is None:
            conn.execute("ROLLBACK")
            raise LookupError(f"Unknown supply item: {item_code}")

        cursor = conn.execute(
            "UPDATE supplies SET stock = stock - ? WHERE item_code = ? AND stock >= ?",
            (quantity, item_code, quantity),
        )
        if cursor.rowcount != 1:
            conn.execute("ROLLBACK")
            raise InsufficientStockError(
                f"Insufficient stock for '{item_code}': requested {quantity}, available {supply[0]}."
            )

        remaining_stock = int(
            conn.execute(
                "SELECT stock FROM supplies WHERE item_code = ?", (item_code,)
            ).fetchone()[0]
        )
        insert = conn.execute(
            """
            INSERT INTO claim_requests (idempotency_key, requester_id, item_code, quantity, status, remaining_stock)
            VALUES (?, ?, ?, ?, 'approved', ?)
            """,
            (idempotency_key, requester_id, item_code, quantity, remaining_stock),
        )
        claim_id = int(insert.lastrowid)
        conn.execute("COMMIT")
        return ClaimResult(
            claim_id=claim_id,
            idempotency_key=idempotency_key,
            requester_id=requester_id,
            item_code=item_code,
            quantity=quantity,
            remaining_stock=remaining_stock,
            status="approved",
            replayed=False,
        )
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def main() -> None:
    conn = sqlite3.connect(":memory:")
    try:
        init_db(conn)
        seed_supply(conn, "NOTEBOOK-A5", "A5 Notebook (Synthetic)", 5)
        seed_supply(conn, "MARKER-BLUE", "Blue Marker (Synthetic)", 2)
        print(f"[init] NOTEBOOK-A5 stock={get_stock(conn, 'NOTEBOOK-A5')}")

        first = claim_supply(
            conn,
            idempotency_key="req-001",
            requester_id="dept-demo-a",
            item_code="NOTEBOOK-A5",
            quantity=3,
        )
        print(
            f"[first claim] id={first.claim_id} replayed={first.replayed} "
            f"remaining={first.remaining_stock} current_stock={get_stock(conn, 'NOTEBOOK-A5')}"
        )

        retry = claim_supply(
            conn,
            idempotency_key="req-001",
            requester_id="dept-demo-a",
            item_code="NOTEBOOK-A5",
            quantity=3,
        )
        print(
            f"[duplicate retry] id={retry.claim_id} replayed={retry.replayed} "
            f"remaining={retry.remaining_stock} current_stock={get_stock(conn, 'NOTEBOOK-A5')}"
        )

        try:
            claim_supply(
                conn,
                idempotency_key="req-002",
                requester_id="dept-demo-b",
                item_code="NOTEBOOK-A5",
                quantity=4,
            )
        except InsufficientStockError as exc:
            print(
                f"[over-claim rejected] {exc} current_stock={get_stock(conn, 'NOTEBOOK-A5')}"
            )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
