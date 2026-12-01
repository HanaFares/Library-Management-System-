from db import fetch_all, execute_query


def list_members(search=""):
    sql = """
        SELECT
            m.mem_id,
            m.f_name,
            m.l_name,
            CONCAT(m.f_name, ' ', m.l_name) AS full_name,
            m.mem_type,
            m.state,
            m.city,
            m.pin_code,
            COALESCE(
                STRING_AGG(mc.contact_no, ', ') WITHIN GROUP (ORDER BY mc.contact_no),
                ''
            ) AS contacts
        FROM dbo.member AS m
        LEFT JOIN dbo.member_contact AS mc ON m.mem_id = mc.mem_id
        WHERE (
            ? = ''
            OR m.f_name LIKE '%' + ? + '%'
            OR m.l_name LIKE '%' + ? + '%'
            OR CONCAT(m.f_name, ' ', m.l_name) LIKE '%' + ? + '%'
            OR m.mem_type LIKE '%' + ? + '%'
            OR m.city LIKE '%' + ? + '%'
            OR m.state LIKE '%' + ? + '%'
            OR m.pin_code LIKE '%' + ? + '%'
            OR mc.contact_no LIKE '%' + ? + '%'
        )
        GROUP BY
            m.mem_id,
            m.f_name,
            m.l_name,
            m.mem_type,
            m.state,
            m.city,
            m.pin_code
        ORDER BY m.mem_id DESC;
    """
    _, rows = fetch_all(sql, (search, search, search, search, search, search, search, search, search))
    return rows


def add_member(f_name, l_name, mem_type, state="", city="", pin_code="", contact_no=""):
    insert_sql = """
        INSERT INTO dbo.member (f_name, l_name, mem_type, state, city, pin_code)
        OUTPUT INSERTED.mem_id
        VALUES (?, ?, ?, ?, ?, ?);
    """
    _, inserted_rows = fetch_all(
        insert_sql,
        (
            f_name,
            l_name,
            mem_type,
            state or None,
            city or None,
            pin_code or None,
        ),
    )
    new_mem_id = inserted_rows[0][0] if inserted_rows else None

    if new_mem_id and contact_no:
        execute_query(
            "INSERT INTO dbo.member_contact (mem_id, contact_no) VALUES (?, ?);",
            (new_mem_id, contact_no),
        )
    return new_mem_id


def update_member(mem_id, f_name, l_name, mem_type, state="", city="", pin_code=""):
    sql = """
        UPDATE dbo.member
        SET f_name = ?,
            l_name = ?,
            mem_type = ?,
            state = ?,
            city = ?,
            pin_code = ?
        WHERE mem_id = ?;
    """
    return execute_query(
        sql,
        (
            f_name,
            l_name,
            mem_type,
            state or None,
            city or None,
            pin_code or None,
            int(mem_id),
        ),
    )


def add_member_contact(mem_id, contact_no):
    return execute_query(
        "INSERT INTO dbo.member_contact (mem_id, contact_no) VALUES (?, ?);",
        (int(mem_id), contact_no),
    )


def delete_member(mem_id):
    mid = int(mem_id)
    execute_query("DELETE FROM dbo.member_contact WHERE mem_id = ?;", (mid,))
    return execute_query("DELETE FROM dbo.member WHERE mem_id = ?;", (mid,))