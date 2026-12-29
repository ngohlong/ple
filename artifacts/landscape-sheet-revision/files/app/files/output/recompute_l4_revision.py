# Verification script — Desert Sage Ranch Ph 3, comment L-4 (run 10/31/2026)
# Sources: CC-PW 1stReview letter 10/09/2026 (L-4); Sheet L-2 Frontage Summary;
# Irrigation Demand Worksheet 08/15/2026; Engineers Estimate 10/10/2026.

frontage = {"Windmill Ln.": 2560, "Interior collector": 1180, "Rainbow Blvd.": 420}
tot = sum(frontage.values())                      # 4,160 lf — matches County basis
required = -(-tot // 20)                          # Title 30 30.64.030(k), medium canopy 1/20 lf, round up
shown = 34 + 16 + 8                               # L-1 plant schedule / L-2 summary
assert (tot, required, shown) == (4160, 208, 58)
print(f"frontage {tot} lf; required {required}; shown {shown}; shortfall {required - shown}")
print(f"spacing as drawn: {tot / shown:.1f} lf/tree vs 20 lf standard")

def af_trees(n):  # gal/tree/yr -> ac-ft/yr
    return n * 2000 / 325851

turf = 18400 * 5.5 / 43560                        # 2.32 ac-ft/yr (HZ-1)
drip = 22200 * 1.0 / 43560                        # 0.51 ac-ft/yr (HZ-2)
print(f"submitted total: {round(turf,2)+round(drip,2)+round(af_trees(74),2):.2f} ac-ft/yr (74 trees)")
print(f"revised  total: {round(turf,2)+round(drip,2)+round(af_trees(required+6+10),2):.2f} ac-ft/yr (224 trees)")

delta = (required - shown) * 485                  # estimate item 7.09, 24" box tree @ $485
print(f"estimate delta (trees only): +${delta:,}; reissue sealed estimate before bond (A-6)")

# Second-round clock: 20 business days from filing (12/25 holiday observed;
# County holidays such as Thanksgiving 11/26-27 are NOT modeled and would only
# shorten the runway). CC-PW letter 10/09/2026, Resubmittal Instructions.
import datetime
def plus20(start):
    d, n = start, 0
    while n < 20:
        d += datetime.timedelta(days=1)
        if d.weekday() < 5 and d != datetime.date(2026, 12, 25):
            n += 1
    return d

r2 = plus20(datetime.date(2026, 11, 30))
print("11/30 + 20 business days =", r2, "-> 12/18 recordation not protected by a 11/30 filing")
r16 = plus20(datetime.date(2026, 11, 16))
print("week-of-11/16 filing + 20 business days =", r16, "-> inside 12/18 by",
      (datetime.date(2026, 12, 18) - r16).days, "days; inside 12/23 statutory deadline")