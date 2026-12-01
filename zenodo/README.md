# Zenodo deposit (built at publication)

The deposit gives the paper and the data a permanent DOI. The OSF registration has been public since 2026-10-26; the deposit waits for the final paper. It follows the registered sharing plan (sections 14 and 15): the paper, the preregistration, the deviations list, the summary tables, the code (MIT) and the data (CC BY 4.0).

## Steps
1. Save the finished paper as `zenodo/paper.pdf`.
2. Build the public copy (`scripts/export_public.sh`, private repo only), put `data/` from the private repo into it (copy, not move), and run `./zenodo/build_package.sh` there. It refuses to run in the private repo, because `code.zip` is the repository at HEAD. It checks the data fingerprints, rebuilds the summary tables, zips the code at HEAD and the data, scans both for API keys, and writes a zip plus its SHA-256. `--draft` does the same without the paper, to check contents.
3. On zenodo.org, sign in (GitHub or ORCID login works), then New upload. Add the files from `zenodo/package/` and fill the form from `metadata.json`.
4. Licence: CC BY 4.0 on the form, with `LICENSE` in the files naming MIT for the code. Public access, then Publish. Zenodo assigns the DOI when you press Publish; files can't be changed after that, only replaced by a new version.
5. Put the DOI in the paper's data statement and in the OSF update, and log it in STUDY.md.

## Files here
- `make_summary_tables.py`: aggregate tables from `data/analysis/` (writes `package/summary-results.{md,csv}`).
- `build_package.sh`: assembles the upload.
- `metadata.json`: the form fields.
- `README-deposit.md`: the README that goes inside the deposit.
- `LICENSE-at-publication`: MIT for code, CC BY 4.0 for data and documents. Also the `LICENSE` of the public copy.
