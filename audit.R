read <- function(k) read.csv(paste0("docs/",k,".csv"))
b <- read("batches")
g <- read("gold")
q <- read("exceptions")
stopifnot(nrow(b)==12,nrow(g)==288,all(g$claims>=11),sum(g$paid_cents)==3058032980)
for (p in b$period){
  x <- subset(b,period==p)
  y <- subset(g,period==p)
  z <- subset(q,period==p)
  stopifnot(sum(y$claims)==x$accepted,sum(z$records)==x$held,
  sum(y$paid_cents)+sum(z$paid_cents)==x$source_cents,
  x$received==x$accepted+x$held)
}
print(aggregate(paid_cents~service,g,sum))
privacy <- read("privacy")
versions <- read("snapshot_compare")
scale <- read("cohort")
stopifnot(sum(privacy$flagged)==200,sum(privacy$unique_claims)==188,
          sum(versions$overstatement_cents)==257663585,
          sum(scale$net_cents)==61478500000,sum(scale$claims)==250000,
          sum(scale$reversed)==5000,nrow(scale)==24)
