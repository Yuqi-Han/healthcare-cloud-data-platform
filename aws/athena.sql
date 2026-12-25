SELECT period,region,sum(claims) AS approved,
       sum(paid_cents)/100.0 AS paid_usd
FROM approved_spending
GROUP BY period,region ORDER BY period,region;
