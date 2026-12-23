-- Creates the database and the two tables. Safe to run more than once.
IF DB_ID('ZorgDB') IS NULL
    CREATE DATABASE ZorgDB;
GO

USE ZorgDB;
GO

--The table is created with constraints to ensure data integrity.
IF OBJECT_ID('dbo.Subtrajecten') IS NULL
CREATE TABLE dbo.Subtrajecten (
    subtraject_id        BIGINT        NOT NULL PRIMARY KEY,
    patient_pseudo_id    VARCHAR(12)   NOT NULL,
    patient_leeftijd     TINYINT       NOT NULL CHECK (patient_leeftijd <= 120),
    patient_geslacht     CHAR(1)       NOT NULL CHECK (patient_geslacht IN ('M', 'V', 'X')),
    agb_code             CHAR(8)       NOT NULL,
    zorginstelling       VARCHAR(100)  NOT NULL,
    zorginstelling_city  VARCHAR(60)   NOT NULL,
    zorginstelling_type  VARCHAR(30)   NOT NULL
        CHECK (zorginstelling_type IN ('General hospital', 'University hospital', 'Clinic')),
    specialisme_code     CHAR(4)       NOT NULL,
    diagnose_code        VARCHAR(4)    NOT NULL,
    zorgproduct_code     CHAR(9)       NOT NULL,
    begindatum           DATE          NOT NULL,
    einddatum            DATE          NOT NULL,
    declaratiebedrag     DECIMAL(10,2) NOT NULL CHECK (declaratiebedrag >= 0),
    -- load metadata (the brief allows extra columns)
    source_file          VARCHAR(200)  NOT NULL,
    loaded_at            DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME(),
    CHECK (einddatum >= begindatum)
);
GO

IF COL_LENGTH('dbo.Subtrajecten', 'updated_at') IS NULL
    ALTER TABLE dbo.Subtrajecten ADD updated_at DATETIME2 NULL;
GO


-- The rejected table is created to store any rejected rows along with the reason for rejection.
IF OBJECT_ID('dbo.Subtrajecten_Rejected') IS NULL
CREATE TABLE dbo.Subtrajecten_Rejected (
    id           INT IDENTITY(1,1) PRIMARY KEY,
    source_file  VARCHAR(200)   NOT NULL,
    line_number  INT            NOT NULL,
    raw_line     NVARCHAR(MAX)  NOT NULL,
    reason       NVARCHAR(MAX)  NOT NULL,
    rejected_at  DATETIME2      NOT NULL DEFAULT SYSUTCDATETIME()
);
GO