select * from read_parquet('{{ env_var("LAKE_RUN") }}/gold/spending.parquet')
