-- Query per confrontare la presenza di NULL tra file CSV e tabella BigQuery per bq_edlgcp_od_competitors.egon_of_easy_del
WITH bigquery_nulls AS (
  SELECT
    column_name,
    null_count,
    null_percentage,
    non_null_count,
    non_null_percentage
  FROM (
    SELECT
      'cod_scala' AS column_name,
      COUNTIF(cod_scala IS NULL) AS null_count,
      ROUND(COUNTIF(cod_scala IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_scala IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_scala IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_building_om' AS column_name,
      COUNTIF(cod_building_om IS NULL) AS null_count,
      ROUND(COUNTIF(cod_building_om IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_building_om IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_building_om IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_building' AS column_name,
      COUNTIF(cod_building IS NULL) AS null_count,
      ROUND(COUNTIF(cod_building IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_building IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_building IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_egon_civico' AS column_name,
      COUNTIF(cod_egon_civico IS NULL) AS null_count,
      ROUND(COUNTIF(cod_egon_civico IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_egon_civico IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_egon_civico IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_egon_strada' AS column_name,
      COUNTIF(cod_egon_strada IS NULL) AS null_count,
      ROUND(COUNTIF(cod_egon_strada IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_egon_strada IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_egon_strada IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_istat_regione' AS column_name,
      COUNTIF(cod_istat_regione IS NULL) AS null_count,
      ROUND(COUNTIF(cod_istat_regione IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_istat_regione IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_istat_regione IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_istat_provincia' AS column_name,
      COUNTIF(cod_istat_provincia IS NULL) AS null_count,
      ROUND(COUNTIF(cod_istat_provincia IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_istat_provincia IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_istat_provincia IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_istat_comune' AS column_name,
      COUNTIF(cod_istat_comune IS NULL) AS null_count,
      ROUND(COUNTIF(cod_istat_comune IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_istat_comune IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_istat_comune IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'des_frazione_comune' AS column_name,
      COUNTIF(des_frazione_comune IS NULL) AS null_count,
      ROUND(COUNTIF(des_frazione_comune IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(des_frazione_comune IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(des_frazione_comune IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'des_particella_toponomastica' AS column_name,
      COUNTIF(des_particella_toponomastica IS NULL) AS null_count,
      ROUND(COUNTIF(des_particella_toponomastica IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(des_particella_toponomastica IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(des_particella_toponomastica IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'des_indirizzo' AS column_name,
      COUNTIF(des_indirizzo IS NULL) AS null_count,
      ROUND(COUNTIF(des_indirizzo IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(des_indirizzo IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(des_indirizzo IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'des_num_civico' AS column_name,
      COUNTIF(des_num_civico IS NULL) AS null_count,
      ROUND(COUNTIF(des_num_civico IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(des_num_civico IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(des_num_civico IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'des_scala_palazzina' AS column_name,
      COUNTIF(des_scala_palazzina IS NULL) AS null_count,
      ROUND(COUNTIF(des_scala_palazzina IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(des_scala_palazzina IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(des_scala_palazzina IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_via' AS column_name,
      COUNTIF(cod_via IS NULL) AS null_count,
      ROUND(COUNTIF(cod_via IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_via IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_via IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'des_coordinate_building' AS column_name,
      COUNTIF(des_coordinate_building IS NULL) AS null_count,
      ROUND(COUNTIF(des_coordinate_building IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(des_coordinate_building IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(des_coordinate_building IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_pop' AS column_name,
      COUNTIF(cod_pop IS NULL) AS null_count,
      ROUND(COUNTIF(cod_pop IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_pop IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_pop IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'qta_ui' AS column_name,
      COUNTIF(qta_ui IS NULL) AS null_count,
      ROUND(COUNTIF(qta_ui IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(qta_ui IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(qta_ui IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_stato_building' AS column_name,
      COUNTIF(cod_stato_building IS NULL) AS null_count,
      ROUND(COUNTIF(cod_stato_building IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_stato_building IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_stato_building IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'cod_stato_palazzina' AS column_name,
      COUNTIF(cod_stato_palazzina IS NULL) AS null_count,
      ROUND(COUNTIF(cod_stato_palazzina IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(cod_stato_palazzina IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(cod_stato_palazzina IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del` UNION ALL
    SELECT
      'dtt_snapshot' AS column_name,
      COUNTIF(dtt_snapshot IS NULL) AS null_count,
      ROUND(COUNTIF(dtt_snapshot IS NULL) / COUNT(*) * 100, 2) AS null_percentage,
      COUNT(*) - COUNTIF(dtt_snapshot IS NULL) AS non_null_count,
      ROUND((COUNT(*) - COUNTIF(dtt_snapshot IS NULL)) / COUNT(*) * 100, 2) AS non_null_percentage
    FROM `tim-cdc-prd-cu00001873p2-l30.bq_edlgcp_od_competitors.egon_of_easy_del`
  )
)

-- Confronto tra CSV e BigQuery (questi valori CSV dovranno essere aggiornati manualmente)
SELECT
  column_name,
  -- Valori dal file CSV
  762313 AS csv_total_rows,
  CAST(null_count_csv AS INT64) AS csv_null_count,
  CAST(null_percentage_csv AS FLOAT64) AS csv_null_percentage,
  -- Valori da BigQuery
  non_null_count + null_count AS bq_total_rows,
  null_count AS bq_null_count,
  null_percentage AS bq_null_percentage,
  -- Differenze
  ABS(CAST(null_percentage_csv AS FLOAT64) - null_percentage) AS percentage_difference
FROM bigquery_nulls
LEFT JOIN UNNEST([
  STRUCT('cod_scala' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_building_om' AS column_name, '762313' AS null_count_csv, '100.0' AS null_percentage_csv),
  STRUCT('cod_building' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_egon_civico' AS column_name, '25970' AS null_count_csv, '3.41' AS null_percentage_csv),
  STRUCT('cod_egon_strada' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_istat_regione' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_istat_provincia' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_istat_comune' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('des_frazione_comune' AS column_name, '582575' AS null_count_csv, '76.42' AS null_percentage_csv),
  STRUCT('des_particella_toponomastica' AS column_name, '579' AS null_count_csv, '0.08' AS null_percentage_csv),
  STRUCT('des_indirizzo' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('des_num_civico' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('des_scala_palazzina' AS column_name, '751328' AS null_count_csv, '98.56' AS null_percentage_csv),
  STRUCT('cod_via' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('des_coordinate_building' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_pop' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('qta_ui' AS column_name, '0' AS null_count_csv, '0.0' AS null_percentage_csv),
  STRUCT('cod_stato_building' AS column_name, '762313' AS null_count_csv, '100.0' AS null_percentage_csv),
  STRUCT('cod_stato_palazzina' AS column_name, '762313' AS null_count_csv, '100.0' AS null_percentage_csv),
  STRUCT('dtt_snapshot' AS column_name, '762313' AS null_count_csv, '100.0' AS null_percentage_csv)
]) AS csv_data
ON bigquery_nulls.column_name = csv_data.column_name
ORDER BY column_name;
