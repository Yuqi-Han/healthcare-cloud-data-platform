select period, sum(records) held, sum(paid_cents) held_cents
from read_csv_auto('docs/exceptions.csv') group by 1
