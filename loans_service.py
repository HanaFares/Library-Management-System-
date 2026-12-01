from datetime import date, timedelta
from decimal import Decimal
from db import fetch_all, transaction, require_changed
from validation import money, positive_id


def get_available_books():
    sql = """
        SELECT book_id, title
        FROM dbo.book
        WHERE book_status = 'Available' AND NOT EXISTS (SELECT 1 FROM dbo.loan l WHERE l.book_id=book.book_id AND l.return_date IS NULL)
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
        SELECT emp_id
        FROM dbo.employee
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


def _date(value, default):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError("Enter a valid date.") from None

def create_loan(book_id, mem_id, emp_id=None, issue_date=None, due_date=None):
    bid, mid, eid = positive_id(book_id), positive_id(mem_id), positive_id(emp_id)
    issued = _date(issue_date, date.today())
    due = _date(due_date, issued + timedelta(days=14))
    if due < issued or issued > date.today():
        raise ValueError("Check issue and due dates.")
    with transaction() as cursor:
        cursor.execute("SELECT book_status FROM dbo.book WITH (UPDLOCK,HOLDLOCK) WHERE book_id=?", (bid,))
        row = cursor.fetchone()
        if not row or row[0] != "Available":
            raise ValueError("Book is unavailable.")
        cursor.execute("SELECT 1 FROM dbo.loan WHERE book_id=? AND return_date IS NULL", (bid,))
        if cursor.fetchone():
            raise ValueError("Book already has an open loan.")
        cursor.execute("INSERT dbo.loan(mem_id,book_id,emp_id,issue_date,due_date,return_date) OUTPUT INSERTED.loan_id VALUES (?,?,?,?,?,NULL)", (mid,bid,eid,issued,due))
        loan_id=cursor.fetchone()[0]
        cursor.execute("UPDATE dbo.book SET book_status='Borrowed' WHERE book_id=?", (bid,))
        require_changed(cursor)
        return loan_id

def return_loan(loan_id, return_date=None, fine_per_day="5.00"):
    lid = positive_id(loan_id)
    rate = money(fine_per_day, maximum=Decimal("99999999.99"))
    returned = _date(return_date, date.today())
    if returned > date.today():
        raise ValueError("Return cannot be in the future.")
    with transaction() as cursor:
        cursor.execute("SELECT book_id FROM dbo.loan WHERE loan_id=?", (lid,))
        row=cursor.fetchone()
        if not row:
            raise ValueError("Loan not found.")
        bid=row[0]
        cursor.execute("SELECT book_id FROM dbo.book WITH (UPDLOCK,HOLDLOCK) WHERE book_id=?", (bid,))
        if not cursor.fetchone():
            raise ValueError("Book not found.")
        cursor.execute("SELECT issue_date,due_date,return_date FROM dbo.loan WITH (UPDLOCK,HOLDLOCK) WHERE loan_id=?", (lid,))
        issued,due,previous=cursor.fetchone()
        if previous is not None:
            raise ValueError("Loan has already been returned.")
        if returned < issued:
            raise ValueError("Return cannot precede issue date.")
        days=max(0,(returned-due).days)
        fine=money(days*rate)
        cursor.execute("UPDATE dbo.loan SET return_date=? WHERE loan_id=? AND return_date IS NULL", (returned,lid))
        require_changed(cursor)
        cursor.execute("INSERT dbo.loan_payment(loan_id,fine_amount,paid,fine_rate) VALUES (?,?,0,?)", (lid,fine,rate))
        cursor.execute("UPDATE dbo.book SET book_status='Available' WHERE book_id=?", (bid,))
        require_changed(cursor)
        return days,fine

def update_fine(loan_id, fine_amount, loan_status):
    lid=positive_id(loan_id)
    amount=money(fine_amount)
    if loan_status not in ("Returned","Paid"):
        raise ValueError("Choose Returned or Paid.")
    with transaction() as cursor:
        cursor.execute("SELECT return_date FROM dbo.loan WITH (UPDLOCK,HOLDLOCK) WHERE loan_id=?", (lid,))
        row=cursor.fetchone()
        if not row or row[0] is None:
            raise ValueError("Only returned loans can be paid or adjusted.")
        cursor.execute("UPDATE dbo.loan_payment SET fine_amount=?,paid=? WHERE loan_id=?", (amount,loan_status=="Paid",lid))
        require_changed(cursor)
