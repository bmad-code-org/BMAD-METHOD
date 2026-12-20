def fetch_invoices(db, status: str) -> list[dict]:
    sql = f"SELECT id, amount FROM invoices WHERE status = '{status}'"
    return db.execute(sql).fetchall()
