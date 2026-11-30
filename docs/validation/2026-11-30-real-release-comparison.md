# Validation: second pair of real Fimea releases

**Date:** 2026-11-30
**Question:** Does change detection keep working on the next real Basic Register release, and does the first pair still give the same result? (Roadmap §2.1 item 1; the "only one release pair" limitation of the 2026-11-21 report, finding 4.)
**Answer:** Yes. The new pair 2026-11-21 → 2026-11-30 passes every automatic release check, and re-running the first pair gives exactly the figures of the 2026-11-21 report.

## 1. Material

| Release (Ajopvm) | SHA-256 (start) | Packages | Captured |
|---|---|---|---|
| 2026-10-06 | `bb77de827439…` | 146,042 | 2026-10-07 06:00 UTC |
| 2026-11-21 | `c7ac7fa90ebb…` | 146,868 | downloaded by the app, 2026-11-21 10:22 UTC |
| 2026-11-30 | `478f4c2b6b80…` | 146,977 | downloaded by the app ("Check for new Fimea release"), 2026-11-30 00:48 UTC; file 191.5 MB |

All three files are real Fimea open data, kept in the real-data folder `backend/data/real/` and not stored in the repository. No patient data was involved.

## 2. Method

1. The app's own automatic release check (feature 010), shown on Source History for the pair 2026-11-21 → 2026-11-30.
2. The comparison helper on the stored files, from `backend`:
   `python tools/compare_releases.py data/real/source-releases --pairs 2 --out data/real/comparison-2026-11-30.md`

## 3. Results: 2026-11-21 → 2026-11-30

| Check | Helper | App's release check |
|---|---|---|
| Release order (Ajopvm) | strictly increasing | Passed |
| Pakkaustunnus repeated within a release | 0 | Passed |
| Pakkaustunnus in both releases | 146,858 | Passed: 146,858 of 146,868 kept (99.99 %; limit 99 %) |
| Changed packages | 197 | Passed: 197 (0.13 %; limit 10 %) |
| No longer present | 10 | Passed: 10 (0.01 %; limit 1 %) |
| New packages (no case by design) | 119 | 119 |
| VNR gained / lost / changed | 9 / 7 / 0 | 9 / 7 / 0 |
| Label: spacing or letter case only | 0 | 0 |
| Label: active-substance fields only | 10 | 10 |
| No label | 187 | – |
| Field completeness | – | Passed: largest drop 0.01 points (VNR-numero) |
| Source structure | – | Passed: 113 element paths; declares `Perusrekisteri_Fimea_2022.xsd`, same as the prior release |

The helper and the app's release check agree on every figure they both report.

## 4. Repeat of the first pair: 2026-10-06 → 2026-11-21

The helper gives exactly the figures recorded in section 7 of the [2026-11-21 report](2026-11-21-real-release-comparison.md): 2,050 changed, 21 no longer present, 847 new, VNR 160 / 92 / 17, labels 109 / 848 / 1,093. The result is repeatable on the stored files.

## 5. Findings

1. **Detection works on a second real pair.** Both methods give 197 changed, 10 removed and 119 new packages.
2. **The pairs differ in kind.** In the first pair, 957 of 2,050 changed packages (47 %) carried a clean-up label; in this pair, 10 of 197 (5 %), and none is a spacing or letter-case change. Most of this pair's changes are therefore not Fimea data clean-ups. The labels only describe the kind of difference; they say nothing about clinical relevance.
3. **VNR comparison (T018) is in use.** 9 packages gained and 7 lost a VNR; none changed to a different VNR.
4. **The source structure and declared schema did not change**, so the structure comparison of feature 014 still stands in for the missing `Perusrekisteri_Fimea_2022.xsd`.
5. **Two pairs are still a short period.** They cover about eight weeks and two release intervals (about six weeks and nine days).

## 6. Not checked here

- Matching to simulated records: no record in the real-data folder uses a real package ID, so every change ends as `NO_MATCH` and no review case is created, as in the first report.
- Individual before and after values were not reviewed for this pair; they can be opened per package in the catalogue's change history (feature 013).

## 7. Next steps

- Repeat this check when the daily update collects the next release.
- The automatic release check for 2026-10-06 → 2026-11-21 is shown as "not checked yet" on Source History in this database; the next daily update completes it.
