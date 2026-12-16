USE DATABASE MF_DB;

CREATE TABLE IF NOT EXISTS SILVER.DQ_REJECTS (
  SOURCE STRING, SOURCE_KEY STRING, REASON STRING, RAW_VALUE STRING,
  REJECTED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- 1. Typed staging: nothing is dropped yet, bad values just become NULL
CREATE OR REPLACE TRANSIENT TABLE SILVER.NAVALL_STG AS
SELECT
  TRY_TO_NUMBER(SCHEME_CODE)                                     AS SCHEME_CODE,
  NULLIF(NULLIF(UPPER(TRIM(ISIN_PAYOUT_GROWTH)), '-'), '')       AS ISIN_1,
  NULLIF(NULLIF(UPPER(TRIM(ISIN_REINVESTMENT)), '-'), '')        AS ISIN_2,
  TRIM(SCHEME_NAME)                                              AS SCHEME_NAME,
  TRIM(PLAN)                                                     AS PLAN,
  TRIM(OPTION)                                                   AS OPTION_NAME,
  TRY_TO_NUMBER(NAV, 18, 6)                                      AS NAV,
  TRY_TO_DATE(NAV_DATE, 'DD-Mon-YYYY')                           AS NAV_DATE,
  TRIM(AMC_NAME)                                                 AS AMC_NAME,
  TRIM(CATEGORY_HEADER)                                          AS CATEGORY_HEADER,
  FILE_DATE, LOADED_AT,
  SCHEME_CODE AS RAW_SCHEME_CODE, NAV AS RAW_NAV, NAV_DATE AS RAW_NAV_DATE
FROM BRONZE.NAVALL_RAW;

-- 2. Rejects (delete first so a rerun doesn't double-log)
DELETE FROM SILVER.DQ_REJECTS WHERE SOURCE = 'NAVALL';

INSERT INTO SILVER.DQ_REJECTS (SOURCE, SOURCE_KEY, REASON, RAW_VALUE)
SELECT 'NAVALL', RAW_SCHEME_CODE,
  CASE WHEN SCHEME_CODE IS NULL THEN 'BAD_SCHEME_CODE'
       WHEN NAV IS NULL         THEN 'NAV_NOT_NUMERIC'
       WHEN NAV <= 0            THEN 'NAV_NOT_POSITIVE'
       WHEN NAV_DATE IS NULL    THEN 'BAD_NAV_DATE'
       WHEN NAV_DATE > CURRENT_DATE() THEN 'FUTURE_NAV_DATE'
  END,
  COALESCE(RAW_NAV, '') || ' | ' || COALESCE(RAW_NAV_DATE, '')
FROM SILVER.NAVALL_STG
WHERE SCHEME_CODE IS NULL OR NAV IS NULL OR NAV <= 0
   OR NAV_DATE IS NULL OR NAV_DATE > CURRENT_DATE();

-- 3. Clean, deduplicated NAV (latest load wins for a repeated scheme + date)
CREATE OR REPLACE TABLE SILVER.NAVALL_CLEAN AS
SELECT SCHEME_CODE, ISIN_1, ISIN_2, SCHEME_NAME, PLAN, OPTION_NAME,
       NAV, NAV_DATE, AMC_NAME, CATEGORY_HEADER, FILE_DATE
FROM SILVER.NAVALL_STG
WHERE SCHEME_CODE IS NOT NULL AND NAV > 0
  AND NAV_DATE IS NOT NULL AND NAV_DATE <= CURRENT_DATE()
QUALIFY ROW_NUMBER() OVER (PARTITION BY SCHEME_CODE, NAV_DATE
                           ORDER BY FILE_DATE DESC, LOADED_AT DESC) = 1;

-- 4. Scheme code <-> ISIN bridge (one code can have two ISINs)
CREATE OR REPLACE TABLE SILVER.SCHEME_ISIN_BRIDGE AS
SELECT DISTINCT SCHEME_CODE, ISIN, ISIN_ROLE
FROM (
  SELECT SCHEME_CODE, ISIN_1 AS ISIN, 'PAYOUT_GROWTH' AS ISIN_ROLE FROM SILVER.NAVALL_CLEAN
  UNION ALL
  SELECT SCHEME_CODE, ISIN_2,         'REINVESTMENT'              FROM SILVER.NAVALL_CLEAN
)
WHERE ISIN IS NOT NULL AND REGEXP_LIKE(ISIN, 'IN[A-Z0-9]{9}[0-9]');

-- 5. Moneycontrol scheme master: pull the useful fields out of the JSON
CREATE OR REPLACE TABLE SILVER.MC_SCHEME AS
WITH launch AS (
  SELECT r.ISIN, f.value:description::STRING AS LAUNCH_RAW
  FROM BRONZE.MC_SCHEME_RAW r, LATERAL FLATTEN(INPUT => r.DATA:info) f
  WHERE f.value:heading::STRING = 'Launch Date'
)
SELECT
  TRY_TO_NUMBER(r.ID)                                         AS MC_ID,
  UPPER(TRIM(r.ISIN))                                         AS ISIN,
  r.URL,
  TRIM(r.SCHEME_NAME)                                         AS SCHEME_NAME,
  r.DATA:short_name::STRING                                   AS SHORT_NAME,
  r.DATA:amc_name::STRING                                     AS AMC_NAME,
  r.DATA:amc_code::STRING                                     AS AMC_CODE,
  r.DATA:category::STRING                                     AS CATEGORY,
  r.DATA:scheme_category::STRING                              AS SCHEME_CATEGORY,
  r.DATA:investment_type::STRING                              AS INVESTMENT_TYPE,
  r.DATA:benchmark::STRING                                    AS BENCHMARK,
  r.DATA:risk_text::STRING                                    AS RISK_LEVEL,
  TRY_TO_NUMBER(REPLACE(r.DATA:aum::STRING, ',', ''), 18, 4)  AS AUM,
  TRY_TO_DATE(r.DATA:nav_date::STRING, 'DD Mon, YYYY')        AS JSON_NAV_DATE,
  TRY_TO_DATE(l.LAUNCH_RAW, 'DD Mon, YYYY')                   AS LAUNCH_DATE,
  TRY_TO_BOOLEAN(r.DATA:is_closed::STRING)                    AS IS_CLOSED,
  r.DATA:closed_date::STRING                                  AS CLOSED_DATE_RAW,
  r.DATA:mc_scheme_code::STRING                               AS MC_SCHEME_CODE,
  r.LOADED_AT
FROM BRONZE.MC_SCHEME_RAW r
LEFT JOIN launch l ON l.ISIN = r.ISIN
QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(r.ISIN)) ORDER BY r.LOADED_AT DESC) = 1;