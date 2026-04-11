/* ============================================================
   Schema hệ thống bãi xe - SQL Server (T-SQL)
   Chuyển từ db_chuan.sql (MySQL). Chạy trong SSMS, có thể chạy lại nhiều lần.
   ============================================================ */

IF DB_ID(N'parking') IS NULL
    CREATE DATABASE parking;
GO

USE parking;
GO

-- 1. Bảng Người dùng (Lưu thông tin tài khoản và xe đăng ký)
IF OBJECT_ID(N'dbo.users', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.users (
        id            INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_users PRIMARY KEY,
        username      NVARCHAR(50)  NOT NULL CONSTRAINT UQ_users_username UNIQUE,
        password      NVARCHAR(255) NOT NULL,
        -- MySQL ENUM('admin','user') -> cột chuỗi + CHECK
        role          NVARCHAR(10)  NOT NULL
                      CONSTRAINT DF_users_role DEFAULT N'user'
                      CONSTRAINT CK_users_role CHECK (role IN (N'admin', N'user')),
        full_name     NVARCHAR(100) NULL,
        phone         NVARCHAR(20)  NULL,
        address       NVARCHAR(255) NULL,
        license_plate NVARCHAR(20)  NULL
    );
END
GO

-- UNIQUE của MySQL cho phép nhiều dòng NULL, còn UNIQUE của SQL Server chỉ cho 1 dòng NULL.
-- Tài khoản mới đăng ký chưa có biển số (NULL) nên phải dùng filtered unique index.
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'UX_users_license_plate' AND object_id = OBJECT_ID(N'dbo.users'))
    CREATE UNIQUE INDEX UX_users_license_plate
        ON dbo.users (license_plate)
        WHERE license_plate IS NOT NULL;
GO

-- 2. Bảng Vé tháng
IF OBJECT_ID(N'dbo.monthly_tickets', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.monthly_tickets (
        id          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_monthly_tickets PRIMARY KEY,
        user_id     INT NOT NULL,
        is_active   BIT NULL CONSTRAINT DF_monthly_tickets_active DEFAULT 0,
        expiry_date DATETIME2(0) NULL,
        fee_due     INT NULL CONSTRAINT DF_monthly_tickets_fee DEFAULT 0,
        -- Trong SQL Server, kiểu TIMESTAMP là rowversion chứ không phải ngày giờ -> dùng DATETIME2
        updated_at  DATETIME2(0) NULL CONSTRAINT DF_monthly_tickets_updated DEFAULT SYSDATETIME(),
        CONSTRAINT FK_monthly_tickets_users
            FOREIGN KEY (user_id) REFERENCES dbo.users(id) ON DELETE CASCADE
    );
END
GO

-- Thay cho "ON UPDATE CURRENT_TIMESTAMP" của MySQL
CREATE OR ALTER TRIGGER dbo.trg_monthly_tickets_updated_at
ON dbo.monthly_tickets
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE t
       SET updated_at = SYSDATETIME()
      FROM dbo.monthly_tickets AS t
      JOIN inserted AS i ON i.id = t.id;
END
GO

-- 3. Bảng Lịch sử đỗ xe (Lưu vết xe ra vào - Hỗ trợ cả Khách vãng lai)
IF OBJECT_ID(N'dbo.parking_logs', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.parking_logs (
        id            INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_parking_logs PRIMARY KEY,
        license_plate NVARCHAR(20) NOT NULL,
        time_in       DATETIME2(0) NOT NULL,
        time_out      DATETIME2(0) NULL
    );
END
GO

-- Index để tăng tốc truy vấn tìm biển số xe khi Camera quét
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = N'idx_license_plate' AND object_id = OBJECT_ID(N'dbo.parking_logs'))
    CREATE INDEX idx_license_plate ON dbo.parking_logs (license_plate);
GO

-- 4. Bảng Doanh thu (Lưu lịch sử dòng tiền)
IF OBJECT_ID(N'dbo.revenue_logs', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.revenue_logs (
        id         INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_revenue_logs PRIMARY KEY,
        amount     INT NOT NULL,
        note       NVARCHAR(255) NULL,
        created_at DATETIME2(0) NULL CONSTRAINT DF_revenue_logs_created DEFAULT SYSDATETIME()
    );
END
GO