"""Fetch the title and description of every BioProject in the MWAS findings.

Reads the unique bioproject accessions from a findings parquet and writes one row per project to
v2/data/bioproject_metadata.parquet: accession, uid, title, description, organism, data type,
registration date and submitter. Publications and abstracts are deliberately not fetched here.

Two things make this cheap. NCBI's esummary takes a few hundred uids per request, and for PRJNA
accessions the uid is simply the numeric suffix (PRJNA642723 -> 642723), so those need no lookup
at all. Only PRJEB and PRJDB need an esearch pass first, because their numbering is a different
namespace: PRJEB38990 would otherwise be read as uid 38990, which is an unrelated project. Every
row is checked against the accession that was asked for, and a mismatch is dropped rather than
stored.

The run is resumable. Accessions already present in the output parquet are skipped and a
checkpoint is written as it goes, so interrupting it costs nothing.

usage:
    python v2/fetch_bioproject_metadata.py                     # every accession, resuming
    python v2/fetch_bioproject_metadata.py --limit 500         # a quick trial
    NCBI_API_KEY=... python v2/fetch_bioproject_metadata.py    # 10 req/s instead of 3
"""

import argparse
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FINDINGS = ROOT / "data" / "results.parquet"
DEFAULT_OUT = ROOT / "v2" / "data" / "bioproject_metadata.parquet"

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
USER_AGENT = "research-script/1.0"

# esummary takes several hundred uids per call; esearch builds an OR query so it is kept smaller
SUMMARY_BATCH = 200
SEARCH_BATCH = 150

# NCBI allows 3 requests a second without a key and 10 with one, and answers 429 when pushed
SLEEP_NO_KEY = 1.0
SLEEP_WITH_KEY = 0.35

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 7

# the esummary field for each output column, flattened straight from the DocumentSummary
FIELDS = {
    "uid": "Project_Id",
    "title": "Project_Title",
    "description": "Project_Description",
    "name": "Project_Name",
    "organism": "Organism_Name",
    "organism_strain": "Organism_Strain",
    "organism_label": "Organism_Label",
    "taxid": "TaxId",
    "project_type": "Project_Type",
    "data_type": "Project_Data_Type",
    "method_type": "Project_MethodType",
    "target_scope": "Project_Target_Scope",
    "target_material": "Project_Target_Material",
    "sequencing_status": "Sequencing_Status",
    "registration_date": "Registration_Date",
    "submitter": "Submitter_Organization",
    "keyword": "Keyword",
}

SCHEMA = {"bioproject": pl.Utf8, **{name: pl.Utf8 for name in FIELDS}, "relevance": pl.Utf8}


def tidy(text):
    """Collapse the whitespace that the XML indentation leaves in descriptions."""
    if text is None:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def eutils(endpoint, params, api_key, sleep):
    """POST to an eutils endpoint, backing off on the statuses NCBI uses for overload."""
    params = list(params.items()) if isinstance(params, dict) else list(params)
    if api_key:
        params.append(("api_key", api_key))
    data = urllib.parse.urlencode(params, doseq=True).encode()
    request = urllib.request.Request(
        f"{BASE}/{endpoint}.fcgi", data=data, headers={"User-Agent": USER_AGENT}
    )

    delay = 2.0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                body = response.read()
            time.sleep(sleep)
            return body
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS or attempt == MAX_ATTEMPTS:
                raise
            print(f"    {endpoint} HTTP {exc.code}, retrying in {delay:.0f}s")
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == MAX_ATTEMPTS:
                raise
            print(f"    {endpoint} {type(exc).__name__}, retrying in {delay:.0f}s")
        time.sleep(delay)
        delay = min(delay * 2, 30)


def chunked(items, size):
    items = list(items)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def parse_summaries(xml):
    """Turn an esummary response into {uid: row}, skipping the error records NCBI returns inline."""
    rows = {}
    for doc in ET.fromstring(xml).iter("DocumentSummary"):
        uid = doc.get("uid")
        if uid is None or doc.find("error") is not None:
            continue
        accession = tidy(doc.findtext("Project_Acc"))
        if not accession:
            continue
        row = {"bioproject": accession}
        for column, field in FIELDS.items():
            row[column] = tidy(doc.findtext(field))
        row["relevance"] = ";".join(
            element.tag.removeprefix("Relevance_").lower()
            for element in doc
            if element.tag.startswith("Relevance_") and (element.text or "").strip().lower() == "yes"
        ) or None
        rows[uid] = row
    return rows


def suffix_uid(accession):
    """The uid for a PRJNA accession is its numeric suffix. Only PRJNA: other archives renumber."""
    if accession.startswith("PRJNA") and accession[5:].isdigit():
        return accession[5:]
    return None


def search_uids(accessions, api_key, sleep):
    """Resolve accessions to uids with esearch, for the archives where the suffix is not the uid."""
    uids = []
    for batch in chunked(accessions, SEARCH_BATCH):
        term = " OR ".join(f"{accession}[Project Accession]" for accession in batch)
        xml = eutils(
            "esearch",
            {"db": "bioproject", "term": term, "retmax": len(batch) * 2, "retmode": "xml"},
            api_key,
            sleep,
        )
        found = [element.text for element in ET.fromstring(xml).iter("Id")]
        uids.extend(found)
        print(f"  esearch {len(batch):>4} accessions -> {len(found):>4} uids")
    return uids


def fetch(accessions, api_key, sleep, on_batch):
    """Fetch every accession, calling on_batch(rows) after each esummary so progress is saved."""
    wanted = set(accessions)

    # the accessions whose uid we already know, and the ones that have to be looked up
    expected = {}
    needs_search = []
    for accession in accessions:
        uid = suffix_uid(accession)
        if uid is None:
            needs_search.append(accession)
        else:
            expected[uid] = accession

    uids = list(expected)
    if needs_search:
        print(f"{len(needs_search)} accessions need an esearch pass (non-PRJNA numbering)")
        uids.extend(search_uids(needs_search, api_key, sleep))

    found, mismatched = set(), []
    for batch in chunked(uids, SUMMARY_BATCH):
        xml = eutils(
            "esummary", {"db": "bioproject", "id": ",".join(batch), "retmode": "xml"}, api_key, sleep
        )
        rows = []
        for uid, row in parse_summaries(xml).items():
            accession = row["bioproject"]
            # a guessed uid that comes back as a different project is dropped, never stored
            if uid in expected and accession != expected[uid]:
                mismatched.append((uid, expected[uid], accession))
                continue
            if accession not in wanted:
                continue
            rows.append(row)
            found.add(accession)
        print(f"  esummary {len(batch):>4} uids -> {len(rows):>4} rows ({len(found)}/{len(wanted)} done)")
        on_batch(rows)

    return found, mismatched


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--findings", type=Path, default=DEFAULT_FINDINGS, help="parquet with a bioproject column")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="parquet to write, appended to on resume")
    parser.add_argument("--api-key", default=os.environ.get("NCBI_API_KEY"), help="NCBI API key, or $NCBI_API_KEY")
    parser.add_argument("--limit", type=int, help="only fetch this many accessions, for a trial run")
    parser.add_argument("--sleep", type=float, help="seconds between requests, default 1.0 or 0.35 with a key")
    parser.add_argument("--refresh", action="store_true", help="refetch everything instead of resuming")
    args = parser.parse_args()

    sleep = args.sleep if args.sleep is not None else (SLEEP_WITH_KEY if args.api_key else SLEEP_NO_KEY)
    print(f"{'using an API key' if args.api_key else 'no API key, limited to 3 requests a second'}, "
          f"{sleep}s between requests")

    accessions = (
        pl.scan_parquet(args.findings)
        .select(pl.col("bioproject").unique())
        .collect()["bioproject"]
        .drop_nulls()
        .sort()
        .to_list()
    )
    print(f"{len(accessions)} unique accessions in {args.findings.name}")

    existing = pl.DataFrame(schema=SCHEMA)
    if args.out.exists() and not args.refresh:
        existing = pl.read_parquet(args.out)
        done = set(existing["bioproject"])
        accessions = [accession for accession in accessions if accession not in done]
        print(f"{len(done)} already in {args.out.name}, {len(accessions)} to fetch")

    if args.limit:
        accessions = accessions[: args.limit]
        print(f"limited to {len(accessions)}")

    if not accessions:
        print("nothing to fetch")
        return

    args.out.parent.mkdir(parents=True, exist_ok=True)
    collected = []

    def save(rows):
        collected.extend(rows)
        if rows:
            frame = pl.concat([existing, pl.DataFrame(collected, schema=SCHEMA)], how="vertical")
            frame.write_parquet(args.out)

    found, mismatched = fetch(accessions, args.api_key, sleep, save)

    missing = [accession for accession in accessions if accession not in found]
    total = pl.read_parquet(args.out).height if args.out.exists() else 0
    print(f"\nwrote {total} rows to {args.out}")
    if mismatched:
        print(f"{len(mismatched)} uid mismatches dropped, e.g. {mismatched[:3]}")
    if missing:
        print(f"{len(missing)} accessions returned nothing (suppressed or withdrawn), e.g. {missing[:5]}")

    if total:
        frame = pl.read_parquet(args.out)
        for column in ("title", "description", "organism"):
            filled = frame[column].is_not_null().sum()
            print(f"  {column:<12} {filled:>6} of {frame.height} ({100 * filled / frame.height:.0f}%)")


if __name__ == "__main__":
    main()
