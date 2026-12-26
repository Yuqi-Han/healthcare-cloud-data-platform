select b.* from read_csv_auto('docs/batches.csv') b
left join {{ ref('quality') }} q using(period)
left join {{ ref('spend') }} a using(period)
where q.held+a.accepted is distinct from b.received or a.paid_cents+q.held_cents is distinct from b.source_cents
