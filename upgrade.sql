-- Upgrade an existing original database; backup first. SQL Server 2019+.
USE library_db;
GO
SET XACT_ABORT ON;
BEGIN TRY
BEGIN TRANSACTION;
IF EXISTS (SELECT book_id FROM dbo.loan WHERE return_date IS NULL GROUP BY book_id HAVING COUNT(*) > 1)
    THROW 50001, 'Resolve duplicate open loans before migration.', 1;
UPDATE b SET book_status = CASE WHEN EXISTS (SELECT 1 FROM dbo.loan l WHERE l.book_id=b.book_id AND l.return_date IS NULL) THEN N'Borrowed' ELSE N'Available' END
FROM dbo.book b;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.loan') AND name=N'UX_loan_open_book')
    CREATE UNIQUE INDEX UX_loan_open_book ON dbo.loan(book_id) WHERE return_date IS NULL;
IF OBJECT_ID(N'dbo.loan_payment', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.loan_payment (
        loan_id int NOT NULL PRIMARY KEY REFERENCES dbo.loan(loan_id),
        fine_amount decimal(12,2) NOT NULL CHECK (fine_amount>=0),
        paid bit NOT NULL DEFAULT 0,
        fine_rate decimal(10,2) NOT NULL DEFAULT 5 CHECK (fine_rate>=0)
    );
    INSERT dbo.loan_payment(loan_id,fine_amount,fine_rate)
    SELECT loan_id, CASE WHEN return_date>due_date THEN DATEDIFF(day,due_date,return_date)*5.00 ELSE 0 END,5
    FROM dbo.loan WHERE return_date IS NOT NULL;
END;
IF OBJECT_ID(N'dbo.CK_book_price_nonnegative',N'C') IS NULL
    ALTER TABLE dbo.book WITH CHECK ADD CONSTRAINT CK_book_price_nonnegative CHECK(book_price>=0);
IF OBJECT_ID(N'dbo.CK_book_status_required',N'C') IS NULL
    ALTER TABLE dbo.book WITH CHECK ADD CONSTRAINT CK_book_status_required CHECK(book_status IS NOT NULL);
COMMIT;
END TRY
BEGIN CATCH
IF @@TRANCOUNT>0 ROLLBACK;
THROW;
END CATCH;
GO
CREATE OR ALTER VIEW dbo.Loan_Fine AS
SELECT l.loan_id,
    CASE WHEN l.return_date IS NULL AND CAST(GETDATE() AS date)>l.due_date THEN 'Overdue'
         WHEN l.return_date IS NULL THEN 'Active'
         WHEN p.paid=1 THEN 'Paid' ELSE 'Returned' END AS loan_status,
    CASE WHEN COALESCE(l.return_date,CAST(GETDATE() AS date))>l.due_date
         THEN DATEDIFF(day,l.due_date,COALESCE(l.return_date,CAST(GETDATE() AS date))) ELSE 0 END AS late_days,
    CAST(COALESCE(p.fine_amount, CASE WHEN COALESCE(l.return_date,CAST(GETDATE() AS date))>l.due_date
         THEN DATEDIFF(day,l.due_date,COALESCE(l.return_date,CAST(GETDATE() AS date)))*5.00 ELSE 0 END) AS decimal(12,2)) AS fine_amount
FROM dbo.loan l LEFT JOIN dbo.loan_payment p ON p.loan_id=l.loan_id;
GO
