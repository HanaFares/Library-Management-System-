from db import fetch_all, transaction, require_changed
from validation import money, required_text, positive_id
from decimal import Decimal


def get_publishers():
    _, rows = fetch_all(
        "SELECT publisher_code, publisher_name FROM dbo.publisher ORDER BY publisher_name;"
    )
    return rows


def get_vendors():
    _, rows = fetch_all(
        "SELECT vendor_code, contact_no FROM dbo.vendor ORDER BY vendor_code;"
    )
    return rows


def get_libraries():
    _, rows = fetch_all(
        "SELECT library_id, library_name FROM dbo.library ORDER BY library_name;"
    )
    return rows


def get_authors():
    _, rows = fetch_all(
        "SELECT author_code, author_name, author_subject FROM dbo.author ORDER BY author_name;"
    )
    return rows


def list_books(search="", status=""):
    sql = """
        SELECT
            b.book_id,
            b.title,
            b.book_price,
            b.book_status,
            b.publisher_code,
            p.publisher_name,
            b.vendor_code,
            b.library_id,
            l.library_name,
            COALESCE(
                STRING_AGG(a.author_name, ', ') WITHIN GROUP (ORDER BY a.author_name),
                ''
            ) AS authors
        FROM dbo.book AS b
        LEFT JOIN dbo.publisher AS p ON b.publisher_code = p.publisher_code
        LEFT JOIN dbo.library AS l ON b.library_id = l.library_id
        LEFT JOIN dbo.book_author AS ba ON b.book_id = ba.book_id
        LEFT JOIN dbo.author AS a ON ba.author_code = a.author_code
        WHERE (? = '' OR b.title LIKE '%' + ? + '%' OR EXISTS (SELECT 1 FROM dbo.book_author x JOIN dbo.author y ON y.author_code=x.author_code WHERE x.book_id=b.book_id AND y.author_name LIKE '%' + ? + '%'))
          AND (? = '' OR b.book_status = ?)
        GROUP BY
            b.book_id,
            b.title,
            b.book_price,
            b.book_status,
            b.publisher_code,
            p.publisher_name,
            b.vendor_code,
            b.library_id,
            l.library_name
        ORDER BY b.book_id DESC;
    """
    _, rows = fetch_all(sql, (search, search, search, status, status))
    return rows


def _book_values(title, book_price, publisher_code, vendor_code, library_id):
    return (required_text(title, 150, "Title"),
            money(book_price, optional=True, maximum=Decimal("999999.99")),
            positive_id(publisher_code), positive_id(vendor_code, optional=True),
            positive_id(library_id))

def _authors(cursor, book_id, author_code):
    if author_code is None:
        return
    codes = author_code if isinstance(author_code, (list, tuple)) else [author_code]
    ids = sorted({positive_id(x) for x in codes if x not in ("", None)})
    cursor.execute("DELETE FROM dbo.book_author WHERE book_id=?", (book_id,))
    for author_id in ids:
        cursor.execute("INSERT dbo.book_author(book_id,author_code) VALUES (?,?)", (book_id, author_id))

def add_book(title, book_price, book_status, publisher_code, vendor_code, library_id, author_code=None):
    values = _book_values(title, book_price, publisher_code, vendor_code, library_id)
    with transaction() as cursor:
        cursor.execute("INSERT dbo.book(title,book_price,publisher_code,vendor_code,library_id,book_status) OUTPUT INSERTED.book_id VALUES (?,?,?,?,?,'Available')", values)
        book_id = cursor.fetchone()[0]
        _authors(cursor, book_id, author_code)
        return book_id

def update_book(book_id, title, book_price, book_status, publisher_code, vendor_code, library_id, author_code=None):
    values = _book_values(title, book_price, publisher_code, vendor_code, library_id)
    with transaction() as cursor:
        cursor.execute("UPDATE dbo.book SET title=?,book_price=?,publisher_code=?,vendor_code=?,library_id=? WHERE book_id=?", (*values, positive_id(book_id)))
        require_changed(cursor)
        _authors(cursor, book_id, author_code)

def delete_book(book_id):
    with transaction() as cursor:
        cursor.execute("SELECT book_id FROM dbo.book WITH (UPDLOCK,HOLDLOCK) WHERE book_id=?", (book_id,))
        if not cursor.fetchone():
            raise ValueError("Book not found.")
        cursor.execute("SELECT 1 FROM dbo.loan WHERE book_id=?", (book_id,))
        if cursor.fetchone():
            raise ValueError("Cannot delete a book with loan history.")
        cursor.execute("DELETE dbo.book_author WHERE book_id=?", (book_id,))
        cursor.execute("DELETE dbo.book WHERE book_id=?", (book_id,))
        require_changed(cursor)

def get_book_author_ids():
    _, rows = fetch_all("SELECT book_id,author_code FROM dbo.book_author")
    result = {}
    for book_id, author_id in rows:
        result.setdefault(book_id, []).append(author_id)
    return result
