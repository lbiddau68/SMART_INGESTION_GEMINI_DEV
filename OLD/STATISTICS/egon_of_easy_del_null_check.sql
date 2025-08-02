-- Query per verificare la presenza di NULL per partizione nella tabella bq_edlgcp_od_competitors.egon_of_easy_del
WITH partitions AS (
  SELECT DISTINCT partition_date
  FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del`
),
partition_data AS (
  SELECT
    partition_date,
    COUNT(*) AS total_rows,
    COUNTIF(cod_scala IS NULL) AS null_cod_scala,
    COUNTIF(cod_building_om IS NULL) AS null_cod_building_om,
    COUNTIF(cod_building IS NULL) AS null_cod_building,
    COUNTIF(cod_egon_civico IS NULL) AS null_cod_egon_civico,
    COUNTIF(cod_egon_strada IS NULL) AS null_cod_egon_strada,
    COUNTIF(cod_istat_regione IS NULL) AS null_cod_istat_regione,
    COUNTIF(cod_istat_provincia IS NULL) AS null_cod_istat_provincia,
    COUNTIF(cod_istat_comune IS NULL) AS null_cod_istat_comune,
    COUNTIF(des_frazione_comune IS NULL) AS null_des_frazione_comune,
    COUNTIF(des_particella_toponomastica IS NULL) AS null_des_particella_toponomastica,
    COUNTIF(des_indirizzo IS NULL) AS null_des_indirizzo,
    COUNTIF(des_num_civico IS NULL) AS null_des_num_civico,
    COUNTIF(des_scala_palazzina IS NULL) AS null_des_scala_palazzina,
    COUNTIF(cod_via IS NULL) AS null_cod_via,
    COUNTIF(des_coordinate_building IS NULL) AS null_des_coordinate_building,
    COUNTIF(cod_pop IS NULL) AS null_cod_pop,
    COUNTIF(qta_ui IS NULL) AS null_qta_ui,
    COUNTIF(cod_stato_building IS NULL) AS null_cod_stato_building,
    COUNTIF(cod_stato_palazzina IS NULL) AS null_cod_stato_palazzina,
    COUNTIF(dtt_snapshot IS NULL) AS null_dtt_snapshot
  FROM
    `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del`
  GROUP BY
    partition_date
)

SELECT
  partition_date,
  total_rows,
  null_cod_scala, ROUND(null_cod_scala / total_rows * 100, 2) AS pct_null_cod_scala,
  null_cod_building_om, ROUND(null_cod_building_om / total_rows * 100, 2) AS pct_null_cod_building_om,
  null_cod_building, ROUND(null_cod_building / total_rows * 100, 2) AS pct_null_cod_building,
  null_cod_egon_civico, ROUND(null_cod_egon_civico / total_rows * 100, 2) AS pct_null_cod_egon_civico,
  null_cod_egon_strada, ROUND(null_cod_egon_strada / total_rows * 100, 2) AS pct_null_cod_egon_strada,
  null_cod_istat_regione, ROUND(null_cod_istat_regione / total_rows * 100, 2) AS pct_null_cod_istat_regione,
  null_cod_istat_provincia, ROUND(null_cod_istat_provincia / total_rows * 100, 2) AS pct_null_cod_istat_provincia,
  null_cod_istat_comune, ROUND(null_cod_istat_comune / total_rows * 100, 2) AS pct_null_cod_istat_comune,
  null_des_frazione_comune, ROUND(null_des_frazione_comune / total_rows * 100, 2) AS pct_null_des_frazione_comune,
  null_des_particella_toponomastica, ROUND(null_des_particella_toponomastica / total_rows * 100, 2) AS pct_null_des_particella_toponomastica,
  null_des_indirizzo, ROUND(null_des_indirizzo / total_rows * 100, 2) AS pct_null_des_indirizzo,
  null_des_num_civico, ROUND(null_des_num_civico / total_rows * 100, 2) AS pct_null_des_num_civico,
  null_des_scala_palazzina, ROUND(null_des_scala_palazzina / total_rows * 100, 2) AS pct_null_des_scala_palazzina,
  null_cod_via, ROUND(null_cod_via / total_rows * 100, 2) AS pct_null_cod_via,
  null_des_coordinate_building, ROUND(null_des_coordinate_building / total_rows * 100, 2) AS pct_null_des_coordinate_building,
  null_cod_pop, ROUND(null_cod_pop / total_rows * 100, 2) AS pct_null_cod_pop,
  null_qta_ui, ROUND(null_qta_ui / total_rows * 100, 2) AS pct_null_qta_ui,
  null_cod_stato_building, ROUND(null_cod_stato_building / total_rows * 100, 2) AS pct_null_cod_stato_building,
  null_cod_stato_palazzina, ROUND(null_cod_stato_palazzina / total_rows * 100, 2) AS pct_null_cod_stato_palazzina,
  null_dtt_snapshot, ROUND(null_dtt_snapshot / total_rows * 100, 2) AS pct_null_dtt_snapshot
FROM
  partition_data
ORDER BY
  partition_date DESC;


-- Query per verificare la presenza di NULL per colonna nella tabella bq_edlgcp_od_competitors.egon_of_easy_del
WITH table_data AS (
  SELECT * FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del`
),
total_count AS (
  SELECT COUNT(*) AS total_rows FROM table_data
)

SELECT
  'cod_scala' AS column_name,
  COUNTIF(cod_scala IS NULL) AS null_count,
  ROUND(COUNTIF(cod_scala IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_scala IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_scala IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_building_om' AS column_name,
  COUNTIF(cod_building_om IS NULL) AS null_count,
  ROUND(COUNTIF(cod_building_om IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_building_om IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_building_om IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_building' AS column_name,
  COUNTIF(cod_building IS NULL) AS null_count,
  ROUND(COUNTIF(cod_building IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_building IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_building IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_egon_civico' AS column_name,
  COUNTIF(cod_egon_civico IS NULL) AS null_count,
  ROUND(COUNTIF(cod_egon_civico IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_egon_civico IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_egon_civico IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_egon_strada' AS column_name,
  COUNTIF(cod_egon_strada IS NULL) AS null_count,
  ROUND(COUNTIF(cod_egon_strada IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_egon_strada IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_egon_strada IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_istat_regione' AS column_name,
  COUNTIF(cod_istat_regione IS NULL) AS null_count,
  ROUND(COUNTIF(cod_istat_regione IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_istat_regione IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_istat_regione IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_istat_provincia' AS column_name,
  COUNTIF(cod_istat_provincia IS NULL) AS null_count,
  ROUND(COUNTIF(cod_istat_provincia IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_istat_provincia IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_istat_provincia IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_istat_comune' AS column_name,
  COUNTIF(cod_istat_comune IS NULL) AS null_count,
  ROUND(COUNTIF(cod_istat_comune IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_istat_comune IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_istat_comune IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'des_frazione_comune' AS column_name,
  COUNTIF(des_frazione_comune IS NULL) AS null_count,
  ROUND(COUNTIF(des_frazione_comune IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(des_frazione_comune IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(des_frazione_comune IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'des_particella_toponomastica' AS column_name,
  COUNTIF(des_particella_toponomastica IS NULL) AS null_count,
  ROUND(COUNTIF(des_particella_toponomastica IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(des_particella_toponomastica IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(des_particella_toponomastica IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'des_indirizzo' AS column_name,
  COUNTIF(des_indirizzo IS NULL) AS null_count,
  ROUND(COUNTIF(des_indirizzo IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(des_indirizzo IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(des_indirizzo IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'des_num_civico' AS column_name,
  COUNTIF(des_num_civico IS NULL) AS null_count,
  ROUND(COUNTIF(des_num_civico IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(des_num_civico IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(des_num_civico IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'des_scala_palazzina' AS column_name,
  COUNTIF(des_scala_palazzina IS NULL) AS null_count,
  ROUND(COUNTIF(des_scala_palazzina IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(des_scala_palazzina IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(des_scala_palazzina IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_via' AS column_name,
  COUNTIF(cod_via IS NULL) AS null_count,
  ROUND(COUNTIF(cod_via IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_via IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_via IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'des_coordinate_building' AS column_name,
  COUNTIF(des_coordinate_building IS NULL) AS null_count,
  ROUND(COUNTIF(des_coordinate_building IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(des_coordinate_building IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(des_coordinate_building IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_pop' AS column_name,
  COUNTIF(cod_pop IS NULL) AS null_count,
  ROUND(COUNTIF(cod_pop IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_pop IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_pop IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'qta_ui' AS column_name,
  COUNTIF(qta_ui IS NULL) AS null_count,
  ROUND(COUNTIF(qta_ui IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(qta_ui IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(qta_ui IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_stato_building' AS column_name,
  COUNTIF(cod_stato_building IS NULL) AS null_count,
  ROUND(COUNTIF(cod_stato_building IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_stato_building IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_stato_building IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'cod_stato_palazzina' AS column_name,
  COUNTIF(cod_stato_palazzina IS NULL) AS null_count,
  ROUND(COUNTIF(cod_stato_palazzina IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(cod_stato_palazzina IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(cod_stato_palazzina IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count UNION ALL
SELECT
  'dtt_snapshot' AS column_name,
  COUNTIF(dtt_snapshot IS NULL) AS null_count,
  ROUND(COUNTIF(dtt_snapshot IS NULL) / total_rows * 100, 2) AS null_percentage,
  total_rows - COUNTIF(dtt_snapshot IS NULL) AS non_null_count,
  ROUND((total_rows - COUNTIF(dtt_snapshot IS NULL)) / total_rows * 100, 2) AS non_null_percentage
FROM table_data, total_count
ORDER BY column_name;
