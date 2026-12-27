# Campus Office Automation · 高校办公自动化系统

There are five notebooks in the storeroom. A department requests three. The database commits the request, but the connection drops before the confirmation arrives. Someone clicks **Retry**. How many notebooks should be left?

Two. The database already has the first request on file. It can return that result even though there are too few notebooks left to fill a second request.

这是我在《数据库原理及应用》课程中做的高校办公自动化系统。领用单提交后，页面没收到回执，库里却可能已经扣了库存。我把这个场景单独写成了一个 SQLite 示例，看看同一张单子再提交一次会发生什么。

## The course project

In *Database Principles and Applications*, I worked on a system for campus announcements, document routing, meetings, mail, attachments, and supply requests.

- The interface used Vue 3, TypeScript, and Element Plus for forms and feedback.
- FastAPI checked permissions on the server for each operation. SQLAlchemy handled data access.
- The MySQL schema separated users, roles, and organizations from business records. Constraints enforced relationships, and indexes supported lookups.

The [attachment test cases](docs/attachment-test-cases.md) use fictional accounts and files. They describe the expected behavior for authorized downloads, denied access, missing files, and filenames with spaces and Chinese characters.

## One request, two attempts

I used an in-memory SQLite database for the [standalone Python example](supply_claim_demo.py). The first request, `req-001`, takes three A5 notebooks from a stock of five. The retry returns the same claim ID with `replayed=True`. The stock count stays at two.

[The transaction](supply_claim_demo.py#L109-L179) starts with `BEGIN IMMEDIATE` and looks up the idempotency key **before** checking stock. Checking stock first would reject a valid retry because only two notebooks remain.

| Request | Database response |
| --- | --- |
| Same key, requester, item, and quantity | Return the original claim and its recorded balance. No second deduction. |
| Same key with a different requester, item, or quantity | Roll back and raise `IdempotencyConflictError`. Stock stays unchanged. |
| New key, insufficient stock | Roll back and raise `InsufficientStockError`. No claim is recorded. |

For a new request, `WHERE stock >= ?` guards the deduction. The stock update and claim insert commit together, and a unique constraint on `idempotency_key` prevents a second record for the same request.

## Check the stock count

The demo finishes with a new request for four notebooks when only two remain. The [unit tests](test_supply_claim_demo.py) also cover a retry after the first request takes the last item. Both files use the Python 3.10+ standard library.

```sh
python supply_claim_demo.py
python -m unittest -v test_supply_claim_demo.py
```
