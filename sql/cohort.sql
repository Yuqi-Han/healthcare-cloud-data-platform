-- Independent scale fixture. Integer keys do not refer to people.
CREATE TABLE plans AS SELECT n plan FROM numbers WHERE n<=12;
CREATE TABLE members AS SELECT n member,18+n%72 age FROM numbers WHERE n<=min(50000,:size);
CREATE TABLE coverage AS SELECT member,1+member%12 plan,1 first_month,24 last_month FROM members;
CREATE TABLE eligibility AS SELECT member,1 eligible FROM members;
CREATE TABLE network AS SELECT n provider,1+n%51 state_id FROM numbers WHERE n<=2000;
CREATE TABLE claims AS
SELECT n claim,1+(n-1)%min(50000,:size) member,1+(n*101+CAST(n/2000 AS INT))%2000 provider,
       1+((n-1)+(n-1)/24)%24 month_no,1000+(n*1777)%500000 initial_cents FROM numbers;
CREATE TABLE lines AS
SELECT claim,1 seq,initial_cents/2 cents FROM claims UNION ALL
SELECT claim,2,initial_cents-initial_cents/2 FROM claims;
CREATE TABLE adjustments AS
SELECT claim,2 version,'Correction' kind,initial_cents+175 amount FROM claims WHERE claim%10=0
UNION ALL SELECT claim,3,'Reversal',0 FROM claims WHERE claim%50=0;
CREATE VIEW events AS
SELECT claim,1 version,'Original' kind,initial_cents amount FROM claims
UNION ALL SELECT * FROM adjustments;
CREATE TABLE payments AS
WITH ranked AS (SELECT *,row_number() over(partition by claim order by version desc) pos FROM events)
SELECT claim,version,amount FROM ranked WHERE pos=1;
CREATE UNIQUE INDEX latest ON payments(claim);
CREATE TABLE audit_events AS SELECT version,kind,count(*) events,sum(amount) gross_cents FROM events GROUP BY version,kind;
CREATE VIEW approved AS
SELECT c.claim,c.month_no,n.state_id,p.plan,a.version,a.amount
FROM claims c JOIN members m USING(member) JOIN coverage v USING(member)
JOIN plans p USING(plan) JOIN eligibility e USING(member) JOIN network n USING(provider)
JOIN payments a USING(claim) WHERE e.eligible=1 AND c.month_no BETWEEN v.first_month AND v.last_month;
CREATE VIEW time_series AS
WITH agg AS (SELECT month_no,count(*) claims,sum(amount) net_cents,
sum(version=3) reversed,sum(version=2) corrected FROM approved GROUP BY month_no)
SELECT *,net_cents-lag(net_cents) OVER (ORDER BY month_no) change_cents,
sum(net_cents) OVER (ORDER BY month_no ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) rolling_cents FROM agg;
CREATE TABLE provider_history AS
SELECT provider,1 valid_from,12 valid_to,'Base' tier FROM network WHERE provider%10=0
UNION ALL SELECT provider,13,24,'New' FROM network WHERE provider%10=0
UNION ALL SELECT provider,1,24,'Base' FROM network WHERE provider%10<>0;
