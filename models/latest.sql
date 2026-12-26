{{ config(materialized='incremental',unique_key='period',incremental_strategy='delete+insert') }}
select period, month_no, net_cents, claims, reversed, corrected
from read_parquet('{{ env_var("LAKE_RUN") }}/scale.parquet')
