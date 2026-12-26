select period, sum(claims) as accepted, sum(paid_cents) as paid_cents
from {{ ref('stg_gold') }} group by 1
