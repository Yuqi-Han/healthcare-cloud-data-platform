-- One adjudicated synthetic claim in silver. Keep money in integer cents.
create unique index claim_key on silver(claim);
create view gold as
select period,region,service,count(*) claims,sum(paid_cents) paid_cents,
       sum(allowed_cents) allowed_cents, sum(allowed_cents-paid_cents) difference_cents
from silver group by period,region,service;
create view monthly as
with base as (select period,sum(claims) claims,sum(paid_cents) paid_cents,
sum(allowed_cents) allowed_cents from gold group by period)
select *,paid_cents-lag(paid_cents) over(order by period) change_cents,
sum(paid_cents) over(order by period) cumulative_cents from base;
create view service_rank as
select *,dense_rank() over(partition by period,region order by paid_cents desc) spend_rank,
round(100.0*paid_cents/sum(paid_cents) over(partition by period,region),2) share_pct from gold;
create view provider_audit as
select s.region,s.service,count(distinct s.provider) providers,count(*) claims,sum(s.paid_cents) paid_cents
from silver s join providers p on s.provider=p.provider and s.region=p.region group by 1,2;
create view orphan as select s.claim from silver s left join providers p using(provider) where p.provider is null;
