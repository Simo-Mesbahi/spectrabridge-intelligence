# Scientific report — initial research release

## Dataset and integrity
Grainit v1: 86 barley, 187 corn and 410 wheat spectra; 351 wavelengths per row (950–1650 nm, 2 nm grid). Authentic acquisition from AuroraNIR, 800 scans per spectrum. Metadata describes detector FWHM of 8 nm, which is distinct from grid spacing. Reflectance quantity follows the supplied example notebook. Original archive MD5 is checked against publisher metadata; SHA-256 and member hashes recorded.

## Exploration
Standardization and PCA on the full dataset are exploratory, not held-out evaluation. K-means on PC1/PC2 only is visual grouping, not species identification. Twelve zero moisture references retained and flagged instead of silently corrected. No regression on moisture claimed. Classification is grouped by country/year as an available proxy, not authenticated lot or instrument groups. One instrument model is reported, no serial identifiers; independent instrument validation impossible. Some test folds lack classes; metrics must not be interpreted as validated scientific identification. See grainit-report.json for measured fold values.

## Reproducibility
Run `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/grainit.py` from repo root; downloads only CC BY archive, verifies its checksum, writes local Bronze archive, Silver Parquet and public evidence. Run `python -m pytest -q`, then `PYTHONPATH=. python scripts/benchmark.py` (synthetic). The frontend is a research snapshot of the results, not a connected lab database.

## Outstanding acceptance gates
NIST authentic JCAMP and multi-instrument validation; independent readers; broader compression profiles; scientifically controlled train/test splitting across instruments, samples and lots; calibrated uncertainty and SNR; extended algorithms, FAISS and deep learning; hosted auth/RLS, audits, backup restore; full five-language copy verification; production load and security review. No 9.8/10 score claimed before measurement.
