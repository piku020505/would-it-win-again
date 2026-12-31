# Would it win again?

[![The word WON with a half-eaten chocolate medal as the O](images/cover-2027.jpg)](https://would-it-win-again.vercel.app)

![Table of the 107 re-run tests](images/screenshot.png)

**Live:** https://would-it-win-again.vercel.app

Upworthy sometimes ran the same A/B test twice. That makes it possible to check something most teams never find out: does a winner win the second time?

- 107 clear winners were tested again. 75% were still ahead (range 66% to 83%), and on average they kept 39% of their first lead (28% to 49%).
- For six months in 2013 most tests were broken. 79% fail a simple traffic split check, against 2% outside that period.
- When versions cost the same to ship, always taking the leader gained 16.9% over an average version. Waiting for 95% gained 2.7%.

The page has a calculator that shrinks your own test result. The [full report](https://would-it-win-again.vercel.app/report.html) lists all 107 tests with both results. The rules I would give a team are in [LAUNCH_POLICY.md](LAUNCH_POLICY.md).

## Run it

Get the archive from [upworthy.natematias.com](https://upworthy.natematias.com/) (I used [this copy](https://github.com/ains-arch/upworthy-hierarchy)), then:

    python src/analyse.py path/to/archive.zip
    python src/build_page.py

`outputs/retests.csv` lists the re-tested pairs.

## Limits

Editors chose what to re-test, so the 107 are not a random sample. This is one news site from 2013 to 2015, and clicks are the only outcome.

Earlier work: [adeelmanaf43/upworthy-ab-test-audit](https://github.com/adeelmanaf43/upworthy-ab-test-audit) audits 4,873 of these tests. The archive's authors were first to warn about the 2013 period.

Data: Upworthy Research Archive by J. Nathan Matias, Kevin Munger, Marianne Aubin Le Quere and Charles Ebersole, CC BY 4.0.
