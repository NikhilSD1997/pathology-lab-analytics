/* =====================================================================
   Load the CSV files into SQL Server.
   Change @path to the folder where you cloned this repo's /data folder.
   (BULK INSERT reads the file from the SQL Server machine's disk.)
   ===================================================================== */
USE PathLabAnalytics;
GO

DECLARE @path NVARCHAR(400) = N'C:\pathology-lab-analytics\data\';
DECLARE @sql  NVARCHAR(MAX);
DECLARE @opts NVARCHAR(200) = N' WITH (FORMAT = ''CSV'', FIRSTROW = 2, FIELDTERMINATOR = '','', ROWTERMINATOR = ''0x0a'', CODEPAGE = ''65001'');';

-- parents first, then children (foreign keys)
SET @sql = N'BULK INSERT dbo.patients    FROM ''' + @path + N'patients.csv'''    + @opts; EXEC (@sql);
SET @sql = N'BULK INSERT dbo.doctors     FROM ''' + @path + N'doctors.csv'''     + @opts; EXEC (@sql);
SET @sql = N'BULK INSERT dbo.tests       FROM ''' + @path + N'tests.csv'''       + @opts; EXEC (@sql);
SET @sql = N'BULK INSERT dbo.orders      FROM ''' + @path + N'orders.csv'''      + @opts; EXEC (@sql);
SET @sql = N'BULK INSERT dbo.order_items FROM ''' + @path + N'order_items.csv''' + @opts; EXEC (@sql);
GO

SELECT 'patients' AS tbl, COUNT(*) AS rows FROM dbo.patients UNION ALL
SELECT 'doctors',  COUNT(*) FROM dbo.doctors  UNION ALL
SELECT 'tests',    COUNT(*) FROM dbo.tests    UNION ALL
SELECT 'orders',   COUNT(*) FROM dbo.orders   UNION ALL
SELECT 'order_items', COUNT(*) FROM dbo.order_items;
