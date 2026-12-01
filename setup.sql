-- Fresh installation only. Run in sqlcmd mode from the repository directory.
:ON ERROR EXIT
USE master;
GO
IF DB_ID(N'library_db') IS NOT NULL
    THROW 50000, 'Database already exists. Use upgrade.sql instead.', 1;
CREATE DATABASE library_db;
GO
:r library_db.sql
:r upgrade.sql
