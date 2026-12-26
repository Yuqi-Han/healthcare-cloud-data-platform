from lake import ROOT, write
from contextlib import closing
import sqlite3, sys

SIZES = dict(demo=10000, standard=250000, benchmark=1000000)
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()


def cohort(path, mode="standard"):
    n = SIZES[mode]
    path.mkdir(exist_ok=True, parents=True)
    target = path / "cohort.db"
    target.unlink(missing_ok=True)
    with closing(sqlite3.connect(target)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(
            "create table numbers(n integer primary key);with recursive seq(x) as (select 1 union all select x+1 from seq where x<%d) insert into numbers select x from seq;"
            % n
        )
        db.executescript((ROOT / "sql/cohort.sql").read_text().replace(":size", str(n)))

        def query(q):
            return [dict(r) for r in db.execute(q)]

        def scalar(q):
            return db.execute(q).fetchone()[0]

        monthly = query("select * from time_series order by month_no")
        for r in monthly:
            i = r["month_no"] - 1
            r["period"] = f"{2024+i//12}-{1+i%12:02}"
        states = query(
            "select state_id,count(*) claims,sum(amount) net_cents from approved group by state_id order by state_id"
        )
        for x in states:
            x["region"] = STATES[x["state_id"] - 1]
        events = query("select * from audit_events order by version")
        tables = "members network plans claims eligibility coverage lines adjustments payments audit_events provider_history".split()
        counts = [
            dict(entity=k, rows=scalar("select count(*) from " + k)) for k in tables
        ]
        expected = scalar(
            "select sum(case when claim%50=0 then 0 when claim%10=0 then initial_cents+175 else initial_cents end) from claims"
        )
        assert (
            expected
            == sum(r["net_cents"] for r in monthly)
            == sum(r["net_cents"] for r in states)
        )
        assert (
            sum(r["claims"] for r in monthly)
            == n
            == scalar(
                "select count(*) from claims join provider_history using(provider) where month_no between valid_from and valid_to"
            )
        )
        assert scalar("select sum(cents) from lines") == events[0]["gross_cents"]
        write(path / "scale.parquet", monthly)
        return dict(cohort=monthly, geography=states, entities=counts, changes=events)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "demo"
    print(cohort(ROOT / "work" / "experiments" / mode, mode)["changes"])
