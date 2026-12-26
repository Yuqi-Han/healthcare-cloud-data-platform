# Release review | Synthetic payer operations

## 1 · A balanced ledger still needs privacy review

The source includes exact replays, negative amounts and invalid mappings. Each row receives one disposition. Identical replays enter their own queue first. The seven queues sum to 1,237 rows, or 4.27% of input. Provider mapping accounts for 339 rows, the largest queue. Resolve the mapping before retrying the affected deliveries. Separately, 188 rows carry unexpected text. Route these to a restricted review even if their amounts would otherwise pass.

The accounting identity is input cents = approved cents + signed held cents. A duplicate is counted on both the source and held sides. A negative held amount stays negative. Neither the held sum nor the hypothetical recovery value is a savings estimate. Compare [exceptions](docs/exceptions.csv) and [monthly totals](docs/batches.csv).

## 2 · Protect the last readable version

In March the candidate has an extra field. In July a canary reappears after projection. Both are rejected before an active pointer is created. In October the drill installs an earlier version missing one record, stages the complete replacement, then interrupts promotion. The test reads the previous reference before retrying. The complete replacement becomes active, and a repeat with the same fingerprint verifies content without publishing a second copy.

An unrestricted wildcard over silver would read both October versions. Consumers must resolve the active references. Atomic file replacement in this single-writer lab is a local guarantee. A concurrent object-store implementation needs conditional updates and an independently reviewed transaction protocol.

## 3 · Read the right period

The December payment total is $2,543,088.85. Reading one paid column from the active December file skips 91.68% of annual rows. Validate totals against a full scan before using the shortcut. For repeated regional queries inspect actual query plans and bytes before adding more partitions. Compression, file size and engine billing all affect cost.

The synthetic generator intentionally varies claim mix and defects. Regional differences cannot support inference about real providers or members. A privacy reviewer should examine combinations of released tables before any use outside this lab.

## 4 · What changes when a control becomes stricter?

At a 4.25% hold threshold six monthly releases would stop, delaying 13,872 otherwise valid rows. At 4.50% only December would stop, delaying 2,310. At 6% all pass this specific gate. Treat the threshold as an operating decision. Keep schema, privacy and integrity stops independent of the rate.

A compliance reviewer needs a separate denominator. The 188 rows in the primary text queue represent 200 text occurrences once 12 repeats are included. Keep a single disposition for cents and multiple flags for review. Our eight labeled classifier examples include one missed spelled-out address and one false alert. The simple marker scan is illustrative. Do not infer production sensitivity from it.

## Scale study

The synthetic cohort contains 250,000 original payments. 25,000 have replacement events, and 5,000 of those later reverse to zero. Ranking the latest event leaves 20,000 corrected and 5,000 reversed claims. The initial $627,321,250 becomes $614,785,000. Replacement values are balances, so adding every event would overstate spending. Dates and eligibility are simplified month indices. The study is independent of the six-state release data.
