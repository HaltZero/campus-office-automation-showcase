# Campus Office Automation · 高校办公自动化系统

Campus Office Automation 1.0 is a web platform for university staff. Offices can send a document to multiple recipients and track who has read it and who has formally acknowledged receipt.

高校办公自动化系统面向高校不同岗位的教职工。办公室发文后，可逐人查看阅读和签收进度。教职工还可以预约会议室、签到、整理纪要，按人员或部门共享资料。

[Attachment test cases](docs/attachment-test-cases.md)

## Daily office work

- **Documents.** An office selects recipients and sends a document. Opening the document records that it was read. A separate acknowledgment records formal receipt, so staff can follow up with individual recipients.
- **Meetings.** Organizers check room schedules for conflicts, record attendance, and keep meeting minutes.
- **Communication and resources.** Staff publish announcements, exchange internal mail and attachments, and share files with individuals or departments. The system also handles asset requests and departmental monthly reports.

## Course project

Developed for *Database Principles and Applications* (《数据库原理及应用》). The interface uses Vue 3, TypeScript, and Element Plus. FastAPI enforces role-based permissions on the server, and SQLAlchemy connects to MySQL. The schema separates people, roles, and departments from office records, with constraints and indexes for relationships and lookups.

The attachment cases use fictional accounts and files to describe expected behavior for authorized downloads, denied access, missing files, and filenames with spaces or Chinese characters.

## Technical example

<details>
<summary>Supply requests and duplicate submissions in SQLite</summary>

This independent [Python example](supply_claim_demo.py) uses an in-memory SQLite database and fictional inventory. The course application uses MySQL. No private application code or office records are included.

The first request, `req-001`, takes three A5 notebooks from a stock of five. A retry returns the same claim ID with `replayed=True` and leaves two notebooks in stock.

[The transaction](supply_claim_demo.py#L109-L179) starts with `BEGIN IMMEDIATE` and looks up the idempotency key before checking stock. This lets the retry retrieve the first result even when stock is too low for a second request.

| Request | Database response |
| --- | --- |
| Same key, requester, item, and quantity | Return the original claim and its recorded balance. No second deduction. |
| Same key with a different requester, item, or quantity | Roll back and raise `IdempotencyConflictError`. Stock stays unchanged. |
| New key, insufficient stock | Roll back and raise `InsufficientStockError`. No claim is recorded. |

For a new request, `WHERE stock >= ?` guards the deduction. The stock update and claim insert commit together, and a unique constraint on `idempotency_key` prevents a second record for the same request.

A new request for four notebooks fails when only two remain. The [unit tests](test_supply_claim_demo.py) also cover a retry after the original request takes the last item. Both files use the Python 3.10+ standard library.

```sh
python supply_claim_demo.py
python -m unittest -v test_supply_claim_demo.py
```

</details>
