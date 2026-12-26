select 1 where (select sum(claims) from {{ ref('latest') }}) <> 250000
or (select count(distinct period) from {{ ref('latest') }}) <> 24
or (select sum(net_cents) from {{ ref('latest') }}) is distinct from (select sum(net_cents) from read_csv_auto('docs/geography.csv'))
