-- Reconciliation: every Bronze row is either clean, rejected, or a duplicate
SELECT
  (SELECT COUNT(*) FROM BRONZE.NAVALL_RAW)                                AS bronze_rows,
  (SELECT COUNT(*) FROM SILVER.NAVALL_CLEAN)                              AS clean_rows,
  (SELECT COUNT(*) FROM SILVER.DQ_REJECTS WHERE SOURCE = 'NAVALL')        AS rejected_rows,
  bronze_rows - clean_rows - rejected_rows                                AS duplicates_removed;

-- Reject reasons
SELECT REASON, COUNT(*) FROM SILVER.DQ_REJECTS GROUP BY 1;

-- Uniqueness: both should return 0 rows
SELECT SCHEME_CODE, NAV_DATE, COUNT(*) FROM SILVER.NAVALL_CLEAN GROUP BY 1, 2 HAVING COUNT(*) > 1;
SELECT ISIN, COUNT(*) FROM SILVER.MC_SCHEME GROUP BY 1 HAVING COUNT(*) > 1;

-- An ISIN mapped to more than one scheme code (investigate if any appear)
SELECT ISIN, COUNT(DISTINCT SCHEME_CODE) AS codes FROM SILVER.SCHEME_ISIN_BRIDGE
GROUP BY 1 HAVING codes > 1;

-- Coverage between the two sources
SELECT COUNT(*) AS mc_isins_not_in_navall
FROM SILVER.MC_SCHEME s LEFT JOIN (SELECT DISTINCT ISIN FROM SILVER.SCHEME_ISIN_BRIDGE) b
  ON s.ISIN = b.ISIN WHERE b.ISIN IS NULL;

-- Parsing worked: should be near-zero NULLs on the fields that matter
SELECT COUNT(*) AS total, COUNT(AMC_NAME) AS has_amc, COUNT(CATEGORY) AS has_category,
       COUNT(AUM) AS has_aum, COUNT(LAUNCH_DATE) AS has_launch_date
FROM SILVER.MC_SCHEME;

-- A few closed funds, so we can decide how to parse the date
SELECT ISIN, IS_CLOSED, CLOSED_DATE_RAW FROM SILVER.MC_SCHEME
WHERE IS_CLOSED = TRUE LIMIT 5;