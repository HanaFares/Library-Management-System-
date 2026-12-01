from db import fetch_all, execute_query, DatabaseError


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
        WHERE (? = '' OR b.title LIKE '%' + ? + '%' OR a.author_name LIKE '%' + ? + '%')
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


def add_book(title, book_price, book_status, publisher_code, vendor_code, library_id, author_code=None):
    price_val = float(book_price) if book_price not in (None, "") else None
    pub_val = int(publisher_code) if publisher_code not in (None, "") else None
    ven_val = int(vendor_code) if vendor_code not in (None, "") else None
    lib_val = int(library_id) if library_id not in (None, "") else None
    status_val = book_status if book_status in ("Available", "Borrowed") else "Available"

    insert_sql = """
        INSERT INTO dbo.book (title, book_price, book_status, publisher_code, vendor_code, library_id)
        OUTPUT INSERTED.book_id
        VALUES (?, ?, ?, ?, ?, ?);
    """
    _, inserted_rows = fetch_all(insert_sql, (title, price_val, status_val, pub_val, ven_val, lib_val))
    new_book_id = inserted_rows[0][0] if inserted_rows else None

    if new_book_id and author_code not in (None, ""):
        execute_query(
            "INSERT INTO dbo.book_author (book_id, author_code) VALUES (?, ?);",
            (new_book_id, int(author_code)),
        )
    return new_book_id


def update_book(book_id, title, book_price, book_status, publisher_code, vendor_code, library_id):
    price_val = float(book_price) if book_price not in (None, "") else None
    pub_val = int(publisher_code) if publisher_code not in (None, "") else None
    ven_val = int(vendor_code) if vendor_code not in (None, "") else None
    lib_val = int(library_id) if library_id not in (None, "") else None
    status_val = book_status if book_status in ("Available", "Borrowed") else "Available"

    sql = """
        UPDATE dbo.book
        SET title = ?,
            book_price = ?,
            book_status = ?,
            publisher_code = ?,
            vendor_code = ?,
            library_id = ?
        WHERE book_id = ?;
    """
    return execute_query(
        sql,
        (title, price_val, status_val, pub_val, ven_val, lib_val, int(book_id)),
    )


def delete_book(book_id):
    bid = int(book_id)
    execute_query("DELETE FROM dbo.book_author WHERE book_id = ?;", (bid,))
    return execute_query("DELETE FROM dbo.book WHERE book_id = ?;", (bid,))