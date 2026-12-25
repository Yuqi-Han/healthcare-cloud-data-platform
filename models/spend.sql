select period, sum(claims) as accepted, sum(paid_cents) as paid_cents
from read_parquet('work/gold/spending.parquet')
group by 1
