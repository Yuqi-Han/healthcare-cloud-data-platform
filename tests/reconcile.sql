select * from {{ ref('spend') }} a full outer join read_csv_auto('docs/batches.csv') b using(period)
where a.accepted is distinct from b.accepted or a.paid_cents is distinct from b.paid_cents
