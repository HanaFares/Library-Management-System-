# Library Management System

A web-based Library Management System built with **Python (Flask)**, **`pyodbc`**, and **Microsoft SQL Server** (`library_db`).

## Features

- **Books & Authors (`/books`)**: Add, search, filter by status (`Available` / `Borrowed`), update, and delete books along with publishers, vendors, libraries, and authors.
- **Members (`/members`)**: Manage library members (`mem_id`, `f_name`, `l_name`, `state`, `city`, `pin_code`, `mem_type`) and phone contacts (`member_contact`), with search, update, and delete support.
- **Loans, Returns & Fines (`/loans`)**: Issue new book loans, filter by loan status (`Active`, `Overdue`, `Returned`, `Paid`), process returns with automatic late-day and fine calculation, and inspect fine data from `Loan_Fine`.
- **Admin & System (`/admin`)**: Monitor database connection status, SQL Server engine details, default loan/fine settings, and live library statistics.

## Project Structure

```text
database project/
├── app.py
├── db.py
├── books_service.py
├── members_service.py
├── loans_service.py
├── admin_service.py
├── requirements.txt
├── README.md
└── templates/
    ├── books.html
    ├── members.html
    ├── loans.html
    └── admin.html

Setup & Run
Make sure Microsoft SQL Server is running and the library_db database is set up with the required tables and views (book, member, member_contact, loan, Loan_Fine, etc.).

Install the ODBC Driver for SQL Server if not already installed.

Install Python dependencies:

Bash
pip install -r requirements.txt
Configure your database connection settings in db.py.

Run the Flask application:

Bash
py app.py
Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.