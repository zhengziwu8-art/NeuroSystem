"""Verify SQLExecutor can be instantiated and rejects non-SELECT safely."""
from src.services.sql_executor import SQLExecutor, get_sql_executor


def run():
    ex = get_sql_executor()
    print("SQLExecutor instance:", isinstance(ex, SQLExecutor))

    # Non-SELECT should be rejected
    r = ex.execute("DROP TABLE users;")
    print("Reject non-select:", not r.get("success", True))


if __name__ == "__main__":
    run()
