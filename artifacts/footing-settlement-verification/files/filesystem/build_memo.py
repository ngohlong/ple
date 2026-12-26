#!/usr/bin/env python3
"""Build Thelbridge Verification Memo Item 051 from the template form."""
import copy
import docx
from docx.shared import Pt
from docx.enum.text import WD_TAB_ALIGNMENT

TEMPLATE = 'Thelbridge_Verification_Memo_TEMPLATE_v1.docx'
OUT = 'Thelbridge_Verification_Memo_Item051_BlockC.docx'

doc = docx.Document(TEMPLATE)
paras = doc.paragraphs

def set_runs(p, parts):
    """parts: list of (text, bold) — clears paragraph runs and rewrites."""
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    for text, bold in parts:
        r = p.add_run(text)
        r.bold = bold
        r.font.name = 'Calibri'
        r.font.size = Pt(10)

def body_para(before_p, parts, size=9, indent=None, space_after=None):
    """Insert a new paragraph before `before_p` with mixed bold/plain runs."""
    p = before_p.insert_paragraph_before('')
    if indent is not None:
        p.paragraph_format.left_indent = indent
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    for item in parts:
        if isinstance(item, str):
            text, bold = item, False
        else:
            text, bold = item
        r = p.add_run(text)
        r.bold = bold
        r.font.name = 'Calibri'
        r.font.size = Pt(size)
    return p

# ------------------------------------------------------------------ header
# Paragraph indices (template): 3 To, 4 From, 5 Date, 6 Subject
set_runs(paras[3], [('To:\t', True),
                    ('Adrian Vance — Project Engineer (Structural/Geotechnical), Thelbridge Project Management Services', False)])
# insert Cc line between From and Date
date_p = paras[5]
cc = body_para(date_p, [('Cc:\t', True),
                        ('Rachel Marlbeck — University Program Director, Thornbury State University, Office of Capital Programs', False)], size=10)
set_runs(paras[4], [('From:\t', True),
                    ('Rahul Nimkar — Geotechnical Reviewer, Thelbridge Project Management Services', False)])
set_runs(paras[5], [('Date:\t', True), ('07/16/2026', False)])
set_runs(paras[6], [('Subject:\t', True),
                    ('Verification of Register Item 051 — Block C Spread Footings; Long-Term Consolidation Settlement of Stratum 2 CL Clay; Correlation with Monitoring Reading 06/26/2026', False)])

# ------------------------------------------------------------------ 1. PURPOSE
purpose_first = [
 'This memorandum responds to Item 051 of the Thelbridge Review Comment and Verification Register — Package A (raised 07/10/2026; verification due 07/20/2026), assigned to the undersigned as Geotechnical Reviewer. The item directs verification of the Block C spread-footing foundations with respect to the long-term settlement of the compressible Stratum 2 CL clay beneath them — Cc = 0.28, e\u2080 = 0.92, \u03c3\u2032\u209a = 1,900 psf, 18-ft layer, stress increase \u0394\u03c3 = 900 psf at mid-layer — against the project settlement tolerances of 1.0 in total and 0.5 in differential, and correlation with the 06/26/2026 monitoring reading of 0.61 in cumulative.',
]
purpose_rest = [
 'The memorandum determines whether the settlement analysis on the project record is complete and reconciled against the project tolerances, states the findings with the working behind them, and issues the recommended disposition of the register item. The substantive evaluation of the 06/26/2026 settlement reading, deferred from Register Item 041, is carried out here.',
]
# replace instruction para 8, add rest before spacer 9
set_body_8 = paras[8]
for r in list(set_body_8.runs):
    r._element.getparent().remove(r._element)
r = set_body_8.add_run(purpose_first[0]); r.font.name='Calibri'; r.font.size=Pt(9)
body_para(paras[9], [purpose_rest[0]])

# ------------------------------------------------------------------ 2. DOCUMENTS REVIEWED
docs = [
 ('Thelbridge Review Comment and Verification Register — Package A', ', last updated 07/15/2026 — Items 041 and 051 (REGISTER sheet); COVER, REFERENCE VALUES and SCHEDULE sheets.'),
 ('Geotechnical Investigation Report, Package A, KGI-2024-0417 Rev.2', ' — Kelbrook Geotechnical, Inc., 02/14/2025 — Principal Recommendation 1; \u00a7\u00a75.2 (Table 5-1), 6.1–6.3, 8.1 (Table 8-1) and 9.1.'),
 ('Vantree Materials Testing Report VMT-2025-0109-CON', ' — Consolidation Test Data, ASTM D2435, samples B-06 U3 and B-08 U2 — T. Brennard, PE, 01/09/2025 (specimen sheets and "Summary — Design Params").'),
 ('Geotechnical Index Test Data', ', Vantree project VMT-2024-0917-PkgA-INDEX, 01/09/2025 (design unit weights for Strata 1–3).' ),
 ('Design Calculation CB-GEO-007', ', "Block C Spread Footing Settlement," Rev.0 — Calloway Braddock Structural Engineers, LLC (G. Nash, PE; M. Halbrook, PE), 09/30/2025 — Sheets 1–5.'),
 ('Specification Section 31 20 00 — Earth Moving', ', Rev.3, 03/06/2026 — Article 3.6 (Settlement Tolerance), page 5 of 6.'),
 ('Settlement Monitoring Records — Block C', ' (SM-BLKC-2026-Rev14), Rowan Bay Constructors Survey Crew 3 — 15 reading rounds 12/12/2025 through 06/26/2026; signed D. Halloran, PLS (OH LS #S-8642), 06/26/2026.'),
 ("Owner's directive", ' — R. Marlbeck (Thornbury State University) to A. Vance (Thelbridge), 07/06/2026 — written verification position and 07/20/2026 status requirement.'),
]
set_runs(paras[11], [])
spacer12 = paras[12]
for i,(name, rest) in enumerate(docs, start=1):
    body_para(spacer12, [f'{i}.  {name}{rest}'], space_after=2)

# ------------------------------------------------------------------ 3. BASIS OF REVIEW
basis = [
 [('Governing requirements. ', True),
  ('Specification Section 31 20 00 Rev.3, Article 3.6.A: total settlement 1.0 in maximum; differential settlement 0.5 in maximum over 30 ft. Article 3.6.B: where predicted or monitored settlements exceed the tolerances of Paragraph A, the Structural Engineer of Record shall be notified in writing and no additional load shall be applied until a written disposition is issued. Article 3.6.C: cumulative settlement approaching either tolerance shall be reported immediately. The same tolerances (1.0 in total / 0.5 in differential, with 1/500 angular distortion) are recorded on the cover of Calculation CB-GEO-007, sourced to AISC Design Guide 3, the Bjerrum limits and the Owner\u2019s Basis of Design memorandum Rev.1 (06/12/2025).', False)],
 [('Geotechnical basis. ', True),
  ('Kelbrook GIR KGI-2024-0417 Rev.2 \u00a75.2 and Table 5-1 (consolidation parameters for the CL clay aquitard); \u00a76.3 (Stratum 2, El. 738.0–720.0, 18 ft, double drainage); \u00a78.1 (one-dimensional consolidation equation Sc = Cc\u00b7H/(1+e\u2080)\u00b7log\u2081\u2080[(\u03c3\u2032\u2080+q)/\u03c3\u2032\u2080] and the sensitivity table, Table 8-1); \u00a79.1 (direction that the EOR explicitly compute consolidation settlement for each governing Block C footing and reconcile it against the settlement tolerances, with mitigation options if tolerance is exceeded).', False)],
 [('Laboratory basis. ', True),
  ('Vantree Report VMT-2025-0109-CON, "Summary — Design Params": Cc = 0.28, Cr = 0.045, e\u2080 = 0.92, \u03c3\u2032\u2080 = 1,850 psf at mid-layer (El. 729.0), \u03c3\u2032\u209a = 1,900 psf (Casagrande), OCR \u2248 1.03, cv = 4.4 \u00d7 10\u207b\u2074 cm\u00b2/s (\u2248 0.042 ft\u00b2/day) virgin range, H = 18 ft, double drainage (H\u1d63\u1d63 = 9 ft). The laboratory states that because \u03c3\u2032\u209a exceeds \u03c3\u2032\u2080 by only about 50 psf, any net stress increase will exceed the preconsolidation pressure and be governed by Cc rather than Cr.', False)],
 [('Basis applied. ', True),
  ('Independent recomputation using the one-dimensional consolidation method as set out in GIR \u00a78.1, with a two-segment recompression/virgin split at \u03c3\u2032\u209a, cross-checked against the GIR Table 8-1 sensitivity values; a time-rate check using the Taylor \u221at-of-time construction with the reported cv; and correlation of the results with the completed calculation (CB-GEO-007), the monitoring record and the Spec 31 20 00 Article 3.6 obligations. This review is a Thelbridge design review; foundation design remains the responsibility of the Engineer of Record.', False)],
]
set_runs(paras[14], [])
spacer15 = paras[15]
for parts in basis:
    body_para(spacer15, parts, space_after=4)

# ------------------------------------------------------------------ 4. FINDINGS
findings = [
 ([('Finding 1 — Calculation CB-GEO-007 contains no consolidation computation. ', True),
   ('CB-GEO-007 Rev.0 (09/30/2025) disposes of Block C serviceability on immediate (elastic) settlement alone. Sheet 3 (Schmertmann method) reports a maximum total immediate settlement of 0.9 in (F-C6), a maximum differential of 0.2 in and an angular distortion of 1/2,150, all stated as within tolerance. Sheet 4 ("Consolidation — Long-Term Settlement Contribution — Stratum 2 CL Clay") lists every required input as "\u2014" and states, verbatim: "Not computed. Serviceability taken from the immediate settlement result on Sheet 3." Sheet 5 transcribes the full VMT-2025-0109-CON parameter set (Cc, Cr, e\u2080, \u03c3\u2032\u2080, \u03c3\u2032\u209a, cv, H = 18 ft, \u0394\u03c3 = 900 psf) "for the record" but applies none of it. The long-term consolidation settlement of the clay stratum — the mechanism the GIR identifies as governing long-term settlement at Block C (GIR \u00a7\u00a76.3, 9.1) — is therefore not computed anywhere on the record.', False)]),
 ([('Finding 2 — The omission is contrary to an express direction of the geotechnical baseline. ', True),
  ('GIR Rev.2, Principal Recommendation 1 (page 1 of the report summary) states that consolidation of the underlying compressible clay under Block C column-load stress increases "must be explicitly computed by the Structural Engineer of Record, using the parameters provided herein, and reconciled against the settlement tolerances specified in the project structural criteria." \u00a79.1 repeats the direction, requires the computation for each governing footing, and sets out the mitigation options (footing-size adjustment, combined footings/mat, or a deep-foundation alternative) if computed settlement exceeds tolerance. \u00a75.2 and the VMT report establish OCR \u2248 1.03, so any net increase beyond roughly 50 psf produces virgin compression on the Cc slope. CB-GEO-007 does not perform this computation, and no later document on the register shows that it was performed.', False)]),
 ([('Finding 3 — Recomputed consolidation settlement is approximately five times the total tolerance. ', True),
  ('Using the project\u2019s own recorded parameters (VMT-2025-0109-CON; GIR Table 5-1) with \u0394\u03c3 = 900 psf taken from CB-GEO-007 Sheet 2 and H = 18 ft = 216 in:  (a)  H/(1+e\u2080) = 216 / 1.92 = 112.5 in.  (b)  Final effective stress at mid-layer: \u03c3\u2032\u2091 = \u03c3\u2032\u2080 + \u0394\u03c3 = 1,850 + 900 = 2,750 psf, which exceeds \u03c3\u2032\u209a = 1,900 psf, so virgin compression governs above 1,900 psf.  (c)  Recompression segment: Cr \u00d7 [H/(1+e\u2080)] \u00d7 log\u2081\u2080(\u03c3\u2032\u209a/\u03c3\u2032\u2080) = 0.045 \u00d7 112.5 \u00d7 log\u2081\u2080(1,900/1,850) \u2248 0.06 in.  (d)  Virgin-compression segment: Cc \u00d7 [H/(1+e\u2080)] \u00d7 log\u2081\u2080(\u03c3\u2032\u2091/\u03c3\u2032\u209a) = 0.28 \u00d7 112.5 \u00d7 log\u2081\u2080(2,750/1,900) = 0.28 \u00d7 112.5 \u00d7 0.1606 \u2248 5.06 in.  (e)  Total primary consolidation settlement Sc \u2248 5.1 in; the single-segment form of GIR \u00a78.1 (Cc applied from \u03c3\u2032\u2080) gives 0.28 \u00d7 112.5 \u00d7 log\u2081\u2080(2,750/1,850) \u2248 5.4 in. Either figure exceeds the 1.0 in total tolerance by a factor of about five, and is consistent with the GIR Table 8-1 sensitivity values (Sc = 3.8 in at q = 600 psf; 5.9 in at q = 1,000 psf). The 0.9 in immediate settlement of CB-GEO-007 Sheet 3 represents only a fraction of the expected total and cannot stand as the settlement verification.', False)]),
 ([('Finding 4 — The time-rate analysis shows consolidation is in its early stages, not complete. ', True),
  ('With cv \u2248 0.042 ft\u00b2/day (VMT-2025-0109-CON, virgin-range average) and double drainage, H\u1d63\u1d63 = 18/2 = 9 ft: t\u2085\u2080 \u2248 0.197 \u00d7 9\u00b2 / 0.042 \u2248 380 days (\u2248 1.0 year), and t\u2097\u2080 \u2248 0.848 \u00d7 9\u00b2 / 0.042 \u2248 1,635 days (\u2248 4.5 years). At the 06/26/2026 reading — 196 days after the 12/12/2025 monitoring baseline — the time factor Tv = cv\u00b7t/H\u1d63\u1d63\u00b2 \u2248 0.10. GIR \u00a78.1 states the same expectation: primary consolidation is "on the order of several years to reach substantial completion." The current settlement state is therefore consistent with early-stage consolidation under an incrementally applied load, not with a completed or stabilizing settlement.', False)]),
 ([('Finding 5 — The monitoring record corroborates the recomputation and shows an accelerating, not stabilizing, trend. ', True),
  ('Settlement Monitoring Records — Block C (Readings sheet): over 15 rounds from the 12/12/2025 baseline, cumulative settlement at 06/26/2026 ranges from \u22120.31 in (MP-12) to \u22120.61 in (MP-7, interior footing with heaviest tributary load). The observed 0.61 in is about 12 percent of the recomputed Sc of Finding 3 — consistent with the Tv \u2248 0.10 of Finding 4. The round-to-round increment at MP-7 has grown from \u22120.03 in in the first intervals to \u22120.06 in (05/29 and 06/12 rounds) and \u22120.07 in (06/26 round); the Cover and Trend Chart sheets record that the rate has not stabilized and that the curve remains concave downward, tracking the staged structural loading through June 2026 (Level-1/2 framing, CMU partitions, roof steel, then podium slab-on-grade placement over Block C). Extreme-point differential at 06/26/2026 is 0.30 in (MP-7 versus MP-12), already 60 percent of the 0.5 in differential tolerance. This reading was logged under Register Item 041 (06/29/2026) with the substantive evaluation deferred to this item; the deferral is resolved here.', False)]),
 ([('Finding 6 — The Spec 31 20 00 Article 3.6 obligations have been triggered but are not discharged on the record. ', True),
  ('At the 06/26/2026 reading, cumulative settlement stands at 61 percent of the 1.0 in total tolerance (and 60 percent of the differential tolerance between extreme points), so the Article 3.6.C duty of immediate reporting as either tolerance is approached is engaged; the monitoring workbook itself notes that continued monitoring is recommended and the rate is not stabilized. Because the predicted settlement computed in Finding 3 exceeds the Article 3.6.A tolerances, Article 3.6.B requires that the EOR be notified in writing and that no additional load be applied to the completed foundation system until a written disposition is issued. The record contains the survey crew\u2019s note recommending continued monitoring, and structural loading over Block C continued through 06/2026 with podium slab placement, but no written EOR disposition is on file.', False)]),
]
set_runs(paras[17], [])
spacer18 = paras[18]
for parts in findings:
    body_para(spacer18, parts, space_after=6)

# ------------------------------------------------------------------ 5. CONCLUSION AND RECOMMENDATION
concl = [
 [('Determination. ', True),
  ('Item 051 is NOT VERIFIED (design review). The settlement analysis of record, CB-GEO-007 Rev.0, is incomplete: it computes only immediate settlement, leaves the Sheet 4 consolidation computation blank, and thereby fails the express direction of GIR Rev.2 \u00a7\u00a78.1 and 9.1 and the requirements of Spec 31 20 00 Article 3.6. Independent recomputation using the project\u2019s own recorded parameters predicts approximately 5.1 in of primary consolidation settlement at the governing mid-block point — about five times the 1.0 in total tolerance — and the monitoring record (0.61 in cumulative and accelerating at 06/26/2026, with Tv \u2248 0.10) corroborates an ongoing, early-stage consolidation. The item cannot be closed on the present record.', False)],
 [('Disposition recommended for the register. ', True),
  ('NOT VERIFIED — Item 051 to remain OPEN pending the actions below. The register item is not a precondition of the 07/22/2026 Level-3 placement in Blocks A/B, which the register SCHEDULE sheet conditions on Items 052, 053 and 057; however, the Spec 31 20 00 Article 3.6.B loading restriction applies to any additional loading of the Block C foundation system, and this determination is to be included in the pre-pour verification package for 07/20/2026.', False)],
 [('Action required before closure: ', True),
  ('(1) Engineer of Record — Gregory Nash, PE, Calloway Braddock Structural Engineers, LLC: issue CB-GEO-007 Rev.1 completing the Sheet 4 computation — per-footing (or governing-footing) one-dimensional consolidation settlement using the VMT-2025-0109-CON parameters and the GIR \u00a78.1 method, with time-rate curves and adjacent-footing differential settlement evaluated against the Article 3.6.A tolerances; and, per GIR \u00a79.1, either a mitigation design (footing-size adjustment to reduce \u0394\u03c3, combined footings or mat, or a deep-foundation alternative) or a sealed written engineering disposition addressing acceptance of the predicted movement and its structural consequences. Because a full Rev.1 by 07/20/2026 may not be achievable, the EOR is to provide a dated completion schedule and interim position in time for Thelbridge\u2019s written status to the Owner on 07/20/2026.  (2) Contractor — Rowan Bay Constructors, Inc. (S. Kendrow, Project Executive; M. Whitfield, Superintendent): transmit to the EOR the written notification required by Spec 31 20 00 Article 3.6.B in respect of the predicted exceedance, together with the monitoring record under Article 3.6.C; continue the 14-day monitoring rounds with immediate reporting as either tolerance is approached or exceeded; and apply no additional load to the Block C foundation system until the EOR\u2019s written disposition is issued.  (3) Thelbridge — A. Vance (register owner): keep Item 051 OPEN pending receipt of the above, and report the item as not cleared in the 07/20/2026 written status to the Owner required by her directive of 07/06/2026.', False)],
]
set_runs(paras[20], [])
spacer21 = paras[21]
for parts in concl:
    body_para(spacer21, parts, space_after=6)

# ------------------------------------------------------------------ signature block
set_runs(paras[23], [('Rahul Nimkar', False)])
set_runs(paras[24], [('Geotechnical Reviewer', False)])
set_runs(paras[26], [('Date:  07/16/2026', False)])

# fix Date field (set_runs signature above uses bold flag; re-set cleanly)
# remove the emptied instruction paragraphs (no runs left)
for p in list(doc.paragraphs):
    if len(p.runs) == 0 and p.text == '':
        # keep template spacer paragraphs (they carry one empty run); only drop run-less ones
        p._element.getparent().remove(p._element)

doc.save(OUT)
print('saved', OUT)
