from datetime import date, datetime
from db import fetch_all, execute_query


def get_available_books():
    sql = """
        SELECT book_id, title
        FROM dbo.book
        WHERE book_status = 'Available'
        ORDER BY title;
    """
    _, rows = fetch_all(sql)
    return rows


def get_members_list():
    sql = """
        SELECT mem_id, CONCAT(f_name, ' ', l_name) AS full_name
        FROM dbo.member
        ORDER BY f_name, l_name;
    """
    _, rows = fetch_all(sql)
    return rows


def get_employee_ids():
    sql = """
        SELECT DISTINCT emp_id
        FROM dbo.loan
        WHERE emp_id IS NOT NULL
        ORDER BY emp_id;
    """
    _, rows = fetch_all(sql)
    return [r[0] for r in rows]


def list_loans(status_filter=""):
    sql = """
        SELECT
            l.loan_id,
            l.book_id,
            b.title AS book_title,
            l.mem_id,
            CONCAT(m.f_name, ' ', m.l_name) AS member_name,
            l.emp_id,
            l.issue_date,
            l.due_date,
            l.return_date,
            COALESCE(
                lf.loan_status,
                CASE
                    WHEN l.return_date IS NOT NULL THEN 'Returned'
                    WHEN CAST(GETDATE() AS DATE) > l.due_date THEN 'Overdue'
                    ELSE 'Active'
                END
            ) AS loan_status,
            COALESCE(
                lf.late_days,
                CASE
                    WHEN l.return_date IS NOT NULL AND l.return_date > l.due_date
                        THEN DATEDIFF(DAY, l.due_date, l.return_date)
                    WHEN l.return_date IS NULL AND CAST(GETDATE() AS DATE) > l.due_date
                        THEN DATEDIFF(DAY, l.due_date, CAST(GETDATE() AS DATE))
                    ELSE 0
                END
            ) AS late_days,
            COALESCE(lf.fine_amount, 0.00) AS fine_amount
        FROM dbo.loan AS l
        INNER JOIN dbo.book AS b ON l.book_id = b.book_id
        INNER JOIN dbo.member AS m ON l.mem_id = m.mem_id
        LEFT JOIN dbo.Loan_Fine AS lf ON l.loan_id = lf.loan_id
        WHERE (
            ? = ''
            OR COALESCE(
                lf.loan_status,
                CASE
                    WHEN l.return_date IS NOT NULL THEN 'Returned'
                    WHEN CAST(GETDATE() AS DATE) > l.due_date THEN 'Overdue'
                    ELSE 'Active'
                END
            ) = ?
        )
        ORDER BY l.loan_id DESC;
    """
    _, rows = fetch_all(sql, (status_filter, status_filter))
    return rows


def create_loan(book_id, mem_id, emp_id=None, issue_date=None, due_date=None):
    bid = int(book_id)
    mid = int(mem_id)
    eid = int(emp_id) if emp_id not in (None, "") else None

    _, book_rows = fetch_all("SELECT book_status FROM dbo.book WHERE book_id = ?;", (bid,))
    if not book_rows:
        raise ValueError("Selected book does not exist.")
    if book_rows[0][0] != "Available":
        raise ValueError("Selected book is not available for loan.")

    insert_loan_sql = """
        INSERT INTO dbo.loan (mem_id, book_id, emp_id, issue_date, due_date, return_date)
        OUTPUT INSERTED.loan_id
        VALUES (
            ?,
            ?,
            ?,
            COALESCE(NULLIF(?, ''), CAST(GETDATE() AS DATE)),
            COALESCE(NULLIF(?, ''), DATEADD(DAY, 14, COALESCE(NULLIF(?, ''), CAST(GETDATE() AS DATE)))),
            NULL
        );
    """
    _, inserted = fetch_all(
        insert_loan_sql,
        (mid, bid, eid, issue_date, due_date, issue_date),
    )
    new_loan_id = inserted[0][0]

    execute_query(
        "UPDATE dbo.book SET book_status = 'Borrowed' WHERE book_id = ?;",
        (bid,),
    )
    return new_loan_id


def return_loan(loan_id, return_date=None, fine_per_day=5.0):
    lid = int(loan_id)
    rate = float(fine_per_day) if fine_per_day not in (None, "") else 5.0

    _, loan_rows = fetch_all(
        "SELECT book_id, due_date FROM dbo.loan WHERE loan_id = ?;",
        (lid,),
    )
    if not loan_rows:
        raise ValueError("Loan record not found.")

    book_id = int(loan_rows[0][0])
    due_dt = loan_rows[0][1]

    if return_date:
        ret_dt = datetime.strptime(return_date, "%Y-%m-%d").date()
    else:
        ret_dt = date.today()

    if hasattr(due_dt, "date"):
        due_dt = due_dt.date()

    late_days = max(0, (ret_dt - due_dt).days)
    fine_amount = round(late_days * rate, 2)

    execute_query(
        "UPDATE dbo.loan SET return_date = ? WHERE loan_id = ?;",
        (ret_dt, lid),
    )
    execute_query(
        "UPDATE dbo.book SET book_status = 'Available' WHERE book_id = ?;",
        (book_id,),
    )
    return late_days, fine_amount


def update_fine(loan_id, fine_amount, loan_status):
    lid = int(loan_id)
    _, loan_rows = fetch_all("SELECT loan_id FROM dbo.loan WHERE loan_id = ?;", (lid,))
    if not loan_rows:
        raise ValueError("Loan record not found.")
    return True