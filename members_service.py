from db import fetch_all, transaction, require_changed
from validation import required_text, optional_text, positive_id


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
            OR EXISTS (SELECT 1 FROM dbo.member_contact x WHERE x.mem_id=m.mem_id AND x.contact_no LIKE '%' + ? + '%')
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


def _member_values(f_name,l_name,mem_type,state,city,pin_code):
    return (required_text(f_name,50,"First name"),required_text(l_name,50,"Last name"),
            required_text(mem_type,30,"Member type"),optional_text(state,50,"State"),
            optional_text(city,50,"City"),optional_text(pin_code,10,"Postal code"))

def _contacts(cursor, mem_id, contacts):
    if contacts is None:
        return
    numbers = sorted({required_text(x,20,"Phone") for x in contacts.split(",") if x.strip()})
    cursor.execute("DELETE dbo.member_contact WHERE mem_id=?", (mem_id,))
    for number in numbers:
        cursor.execute("INSERT dbo.member_contact(mem_id,contact_no) VALUES (?,?)", (mem_id,number))

def add_member(f_name,l_name,mem_type,state="",city="",pin_code="",contact_no=""):
    with transaction() as cursor:
        cursor.execute("INSERT dbo.member(f_name,l_name,mem_type,state,city,pin_code) OUTPUT INSERTED.mem_id VALUES (?,?,?,?,?,?)", _member_values(f_name,l_name,mem_type,state,city,pin_code))
        mem_id=cursor.fetchone()[0]
        _contacts(cursor,mem_id,contact_no)
        return mem_id

def update_member(mem_id,f_name,l_name,mem_type,state="",city="",pin_code="",contact_no=None):
    with transaction() as cursor:
        cursor.execute("UPDATE dbo.member SET f_name=?,l_name=?,mem_type=?,state=?,city=?,pin_code=? WHERE mem_id=?", (*_member_values(f_name,l_name,mem_type,state,city,pin_code),positive_id(mem_id)))
        require_changed(cursor)
        _contacts(cursor,mem_id,contact_no)

def delete_member(mem_id):
    with transaction() as cursor:
        cursor.execute("SELECT mem_id FROM dbo.member WITH (UPDLOCK,HOLDLOCK) WHERE mem_id=?", (mem_id,))
        if not cursor.fetchone():
            raise ValueError("Member not found.")
        cursor.execute("SELECT 1 FROM dbo.loan WHERE mem_id=?", (mem_id,))
        if cursor.fetchone():
            raise ValueError("Cannot delete a member with loan history.")
        cursor.execute("DELETE dbo.member_contact WHERE mem_id=?", (mem_id,))
        cursor.execute("DELETE dbo.member WHERE mem_id=?", (mem_id,))
        require_changed(cursor)
