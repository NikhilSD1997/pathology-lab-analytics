/* =====================================================================
   Pathology Lab Analytics - schema (Microsoft SQL Server / T-SQL)
   Synthetic data only. Load the CSVs from /data with 02_load_data.sql
   ===================================================================== */

IF DB_ID('PathLabAnalytics') IS NULL CREATE DATABASE PathLabAnalytics;
GO
USE PathLabAnalytics;
GO

DROP TABLE IF EXISTS dbo.order_items;
DROP TABLE IF EXISTS dbo.orders;
DROP TABLE IF EXISTS dbo.tests;
DROP TABLE IF EXISTS dbo.doctors;
DROP TABLE IF EXISTS dbo.patients;
GO

CREATE TABLE dbo.patients (
    patient_id   VARCHAR(10)  NOT NULL PRIMARY KEY,
    gender       CHAR(1)      NOT NULL,
    age          INT          NOT NULL,
    area         VARCHAR(50)  NOT NULL
);

CREATE TABLE dbo.doctors (
    doctor_id    VARCHAR(10)  NOT NULL PRIMARY KEY,
    doctor_name  VARCHAR(100) NOT NULL,
    specialty    VARCHAR(50)  NOT NULL
);

CREATE TABLE dbo.tests (
    test_code        VARCHAR(10)  NOT NULL PRIMARY KEY,
    test_name        VARCHAR(100) NOT NULL,
    department       VARCHAR(50)  NOT NULL,
    price            INT          NOT NULL,
    tat_target_hours INT          NOT NULL
);

CREATE TABLE dbo.orders (
    order_id        VARCHAR(10)  NOT NULL PRIMARY KEY,
    patient_id      VARCHAR(10)  NOT NULL REFERENCES dbo.patients(patient_id),
    doctor_id       VARCHAR(10)  NOT NULL REFERENCES dbo.doctors(doctor_id),
    order_datetime  DATETIME2(0) NOT NULL,
    payment_mode    VARCHAR(30)  NOT NULL,
    gross_amount    INT          NOT NULL,
    discount_amount INT          NOT NULL,
    net_amount      INT          NOT NULL
);

CREATE TABLE dbo.order_items (
    order_item_id       INT          NOT NULL PRIMARY KEY,
    order_id            VARCHAR(10)  NOT NULL REFERENCES dbo.orders(order_id),
    test_code           VARCHAR(10)  NOT NULL REFERENCES dbo.tests(test_code),
    sample_collected_at DATETIME2(0) NOT NULL,
    result_entered_at   DATETIME2(0) NOT NULL,
    approved_at         DATETIME2(0) NOT NULL,
    is_abnormal         BIT          NOT NULL
);

CREATE INDEX IX_orders_datetime   ON dbo.orders(order_datetime);
CREATE INDEX IX_orders_doctor     ON dbo.orders(doctor_id);
CREATE INDEX IX_items_order       ON dbo.order_items(order_id);
CREATE INDEX IX_items_test        ON dbo.order_items(test_code);
GO
