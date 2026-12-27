"""Would it win again? Audit of 32,487 real Upworthy A/B tests. Writes outputs/results.json."""
import json, sys, zipfile
import numpy as np, pandas as pd
from scipy.stats import chi2, norm

ZIP = sys.argv[1] if len(sys.argv) > 1 else "data/upworthy-archive-datasets.zip"
rng = np.random.default_rng(7); R = {}

# ---------- load ----------
z, parts = zipfile.ZipFile(ZIP), []
for n in z.namelist():
    if n.endswith(".csv") and "MACOSX" not in n and "undeployed" not in n:
        x = pd.read_csv(z.open(n), low_memory=False); x["file"] = n.split("packages")[0].split("archive-")[-1].strip("-"); parts.append(x)
u = pd.concat(parts, ignore_index=True).rename(columns={"clickability_test_id": "test"})
u["created"] = pd.to_datetime(u.created_at, utc=True, format="mixed")
for c in ("headline", "eyecatcher_id", "excerpt", "lede"): u[c] = u[c].fillna("").str.strip()
R["loaded"] = {"tests": int(u.test.nunique()), "packages": len(u), "impressions": int(u.impressions.sum()), "clicks": int(u.clicks.sum())}

# ---------- 1. was traffic split evenly? ----------
g = u.groupby("test")
t = pd.DataFrame({"arms": g.size(), "mean": g.impressions.mean(), "created": g.created.min(), "file": g.file.first()})
m = u.test.map(t["mean"]); t["chi"] = ((u.impressions-m)**2/m).groupby(u.test).sum(); t["p"] = chi2.sf(t.chi, t.arms-1)
t = t[t.arms > 1]
t["bad_window"] = (t.created >= "2013-06-25") & (t.created < "2014-01-11")
t["valid"] = (t.p >= .01) & ~t.bad_window
R["split_check"] = {"multi_arm": len(t), "in_window": int(t.bad_window.sum()), "fail_inside": (t.p[t.bad_window] < .01).mean(),
                    "fail_outside": (t.p[~t.bad_window] < .01).mean(), "valid": int(t.valid.sum())}
w = t.assign(week=t.created.dt.tz_localize(None).dt.to_period("W").dt.start_time.astype(str)).groupby("week").agg(n=("p", "size"), fail=("p", lambda s: (s < .01).mean())).reset_index()
R["split_by_week"] = w.to_dict("records")

# ---------- 2. what did editors do with the result? ----------
v = u[u.test.map(t.valid).fillna(False).astype(bool)].copy(); v["ctr"] = v.clicks/v.impressions
v["rank"] = v.groupby("test").ctr.rank(ascending=False, method="min")
won = v[v.winner.astype(bool)]
R["editors"] = {"tests_with_named_winner": int(won.test.nunique()), "picked_leader": (won["rank"] == 1).mean()}

def z_of(c1, n1, c2, n2):
    p = (c1+c2)/(n1+n2); s = np.sqrt(p*(1-p)*(1/n1+1/n2)); return np.where(s > 0, (c1/n1-c2/n2)/np.where(s > 0, s, 1), 0)

# ---------- 3. haircut model, fitted on the exploratory file only ----------
v["x"] = np.log((v.clicks+.5)/(v.impressions-v.clicks+.5)); v["s2"] = 1/(v.clicks+.5)+1/(v.impressions-v.clicks+.5)
TAUS = np.array([.01, .05, .1, .2, .35, .6])   # possible sizes of the real differences between packages in one test
def test_loglik(d):
    """Log-likelihood of each test's arms under each tau, with the test's own average unknown."""
    out = {}
    for j, tau in enumerate(TAUS):
        p = 1/(tau**2+d.s2); k = d.test; W = p.groupby(k).sum(); mu = (p*d.x).groupby(k).sum()/W
        out[j] = .5*np.log(p).groupby(k).sum()-.5*np.log(W)-.5*(p*(d.x-k.map(mu))**2).groupby(k).sum()
    return pd.DataFrame(out)
def fit_weights(ll, w=None):
    w = np.ones(len(TAUS))/len(TAUS); L = np.exp(ll.sub(ll.max(axis=1), axis=0).to_numpy())
    for _ in range(3000): q = L*w; q /= q.sum(1, keepdims=True); w = q.mean(0)
    return w
ex = v[v.file == "exploratory"]; ex = ex[ex.groupby("test").x.transform("size") > 1]
W = fit_weights(test_loglik(ex)); R["model"] = {"tests_used": int(ex.test.nunique()), "taus": TAUS.tolist(), "weights": W.tolist()}
def expect(d, s2, ll):
    """d = observed log lead, s2 = its variance, ll = the test's own likelihoods. Returns expected lead and chance the leader is really better."""
    q = np.exp(ll.sub(ll.max(axis=1), axis=0).to_numpy())*W; q /= q.sum(1, keepdims=True)
    t2 = 2*TAUS**2; d, s2 = np.asarray(d)[:, None], np.asarray(s2)[:, None]; m = d*t2/(t2+s2); sd = np.sqrt(t2*s2/(t2+s2))
    return (q*m).sum(1), (q*norm.cdf(m/sd)).sum(1)
lo2 = lambda c, n: np.log((c+.5)/(n-c+.5)); var2 = lambda c, n: 1/(c+.5)+1/(n-c+.5)

# ---------- 4. real re-tests: same headline, image, excerpt and lede run again in another test ----------
v["pkg"] = v.headline+"|"+v.eyecatcher_id+"|"+v.excerpt+"|"+v.lede
a = v.groupby(["test", "pkg"], as_index=False).agg(impressions=("impressions", "sum"), clicks=("clicks", "sum"), created=("created", "min"), headline=("headline", "first"), img=("eyecatcher_id", "first"))
a["created"] = a.test.map(t.created)
b = a.merge(a, on="pkg", suffixes=("1", "2")); b = b[b.created1 < b.created2]
b = b[b.groupby(["test1", "test2"]).pkg.transform("size") >= 2]
R["retests_all"] = int(b.groupby(["test1", "test2"]).ngroups)
used, rows = set(), []
for (t1, t2), x in b.sort_values("created2").groupby(["test1", "test2"], sort=False):
    if t1 in used or t2 in used: continue              # each test is used once, so pairs are independent
    used |= {t1, t2}
    x = x.assign(r=x.clicks1/x.impressions1).sort_values("r", ascending=False); B, S = x.iloc[0], x.iloc[1]
    rows.append(dict(test1=t1, test2=t2, shared=len(x), B=B.headline1, S=S.headline1, same_img=B.img1 == S.img1, hours=(B.created2-B.created1).total_seconds()/3600,
        cb1=B.clicks1, nb1=B.impressions1, cs1=S.clicks1, ns1=S.impressions1, cb2=B.clicks2, nb2=B.impressions2, cs2=S.clicks2, ns2=S.impressions2))
r = pd.DataFrame(rows)
r["z1"], r["z2"] = z_of(r.cb1, r.nb1, r.cs1, r.ns1), z_of(r.cb2, r.nb2, r.cs2, r.ns2)
r["lead1"], r["lead2"] = r.cb1/r.nb1-r.cs1/r.ns1, r.cb2/r.nb2-r.cs2/r.ns2
r["d1"], r["d2"] = lo2(r.cb1, r.nb1)-lo2(r.cs1, r.ns1), lo2(r.cb2, r.nb2)-lo2(r.cs2, r.ns2)
r["v1"] = var2(r.cb1, r.nb1)+var2(r.cs1, r.ns1)
r["dm"], r["p_ahead"] = expect(r.d1, r.v1, test_loglik(v[v.test.isin(r.test1)]).loc[r.test1])
def boot(f, q, n=2000):
    i = rng.integers(0, len(q), (n, len(q))); return list(np.percentile([f(q.iloc[j]) for j in i], [2.5, 97.5]))
def summary(q):
    return {"n": len(q), "ahead": (q.lead2 > 0).mean(), "ahead_ci": boot(lambda k: (k.lead2 > 0).mean(), q, 800), "significant_again": (q.z2 > 1.96).mean(), "significant_loss": (q.z2 < -1.96).mean(),
            "lead_first": q.lead1.mean(), "lead_second": q.lead2.mean(), "kept": q.lead2.sum()/q.lead1.sum(), "kept_ci": boot(lambda k: k.lead2.sum()/k.lead1.sum(), q, 800), "model_ahead": q.p_ahead.mean()}
R["retests"] = {"independent": len(r), "median_hours": r.hours.median(), "all": summary(r), "called_winners": summary(r[r.z1 > 1.96]),
                "by_evidence": {f"{lo}-{hi}": summary(r[(r.z1 > lo) & (r.z1 <= hi)]) for lo, hi in ((0, 1), (1, 1.96), (1.96, 2.58), (2.58, 99))}}
q = r[r.z1 > 1.96]
R["model_check"] = {"seen_first": q.d1.mean(), "model_said": q.dm.mean(), "seen_in_retest": q.d2.mean(), "rmse_raw": ((q.d1-q.d2)**2).mean()**.5, "rmse_model": ((q.dm-q.d2)**2).mean()**.5}

# ---------- 5. every valid test split in half: many more tests, artificial re-run ----------
s = v[["test", "file", "impressions", "clicks"]].copy()
s["c1"] = rng.binomial(s.clicks, .5); s["n1"] = rng.binomial(s.impressions-s.clicks, .5)+s.c1; s["c2"], s["n2"] = s.clicks-s.c1, s.impressions-s.n1
s = s[(s.n1 > 0) & (s.n2 > 0)]; s["r1"] = s.c1/s.n1; s = s.sort_values(["test", "r1"], ascending=[True, False]); s["i"] = s.groupby("test").cumcount()
one, two = s[s.i == 0].set_index("test"), s[s.i == 1].set_index("test"); one, two = one.align(two, join="inner", axis=0)
f = pd.DataFrame({"z1": z_of(one.c1, one.n1, two.c1, two.n1), "lead1": one.r1-two.r1, "lead2": one.c2/one.n2-two.c2/two.n2, "z2": z_of(one.c2, one.n2, two.c2, two.n2), "file": one.file})
hs = s[["test"]].copy(); hs["x"], hs["s2"] = lo2(s.c1, s.n1), var2(s.c1, s.n1)
f["dm"], f["p"] = expect(lo2(one.c1, one.n1)-lo2(two.c1, two.n1), var2(one.c1, one.n1)+var2(two.c1, two.n1), test_loglik(hs).loc[f.index])
f["d2"] = lo2(one.c2, one.n2)-lo2(two.c2, two.n2); f["d1"] = lo2(one.c1, one.n1)-lo2(two.c1, two.n1)
cf = f[f.file != "exploratory"]                         # the model never saw these
f1 = cf[cf.z1 > 1.96]; R["split_half"] = {"tests": len(cf), "called": len(f1), "kept": f1.lead2.sum()/f1.lead1.sum(), "ahead": (f1.lead2 > 0).mean(), "model_said": f1.dm.mean(), "seen_again": f1.d2.mean(), "seen_first": f1.d1.mean()}
b10 = pd.cut(cf.p, [0, .55, .6, .65, .7, .75, .8, .85, .9, .95, 1]); R["calibration"] = [{"said": k.p.mean(), "was": (k.lead2 > 0).mean(), "n": len(k)} for _, k in cf.groupby(b10, observed=True)]

# ---------- 6. launch rules, compared on the second half ----------
avg = (s.c2/s.n2).groupby(s.test).mean(); lead2 = (one.c2/one.n2); ix = cf.index
gain = lambda mask: float((np.where(mask, lead2[ix]-avg[ix], 0)).mean()/avg[ix].mean())
R["rules"] = {"always_ship_leader": gain(np.ones(len(ix), bool)), "ship_only_if_95": gain(cf.z1 > 1.96), "ship_only_if_99": gain(cf.z1 > 2.58), "share_95": (cf.z1 > 1.96).mean(), "share_99": (cf.z1 > 2.58).mean(),
              "claimed_always": float((one.r1[ix]-(s.r1.groupby(s.test).mean())[ix]).mean()/s.r1.groupby(s.test).mean()[ix].mean())}
json.dump(R, open("outputs/results.json", "w"), indent=1, default=float)
r.drop(columns=["d1", "d2", "dm", "v1"]).to_csv("outputs/retests.csv", index=False)
print(json.dumps({k: x for k, x in R.items() if k != "split_by_week"}, default=lambda x: round(float(x), 4), indent=0).replace("\n", " "))
