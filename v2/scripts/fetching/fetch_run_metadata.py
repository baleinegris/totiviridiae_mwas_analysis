"""Map every MWAS run to its BioSample and BioProject, then collect the metadata terms per project.

Three stages, each resumable and each writing its own table under the dataset's data directory:

  runs        every run accession in the MWAS input -> BioSample, BioProject, study, organism.
              efetch db=sra rettype=runinfo is the only endpoint that takes run accessions
              directly. It answers with no header row, so the 47 columns are read positionally
              and each row is checked before it is kept.
  samples     every BioSample -> its Attribute elements, one row per attribute.
  group       the two tables joined and grouped into per-BioProject metadata terms with example
              values, which is what the control-labelling prompt is built from.

Two NCBI traps are worked around here, both of which corrupt the output silently rather than
failing. efetch db=biosample substitutes accessions across namespaces: asked for SAMEA2046881 it
returns SAMN02046881, a real but unrelated sample, and the same for SAMD. Only SAMN uids equal
their numeric suffix. So every BioSample goes through esearch [Accession] first and every record
that comes back is checked against the accession that was asked for. And runinfo returns extra
sibling runs from the same study alongside the ones requested, so rows are filtered to the runs
actually asked for.

BioProject is taken from runinfo, not from the BioSample's own bioproject link: a third of
BioSample records carry no such link, and a few disagree with SRA.

usage:
    python v2/scripts/fetching/fetch_run_metadata.py                      # all three stages
    python v2/scripts/fetching/fetch_run_metadata.py --stage runs
    python v2/scripts/fetching/fetch_run_metadata.py --limit 2000         # a quick trial
    NCBI_API_KEY=... python v2/scripts/fetching/fetch_run_metadata.py     # 10 req/s instead of 3
"""

import argparse
import csv
import gzip
import http.client
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "scripts"))
from dataset import add_dataset_argument, from_args  # noqa: E402

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
USER_AGENT = "research-script/1.0"

# runinfo truncates above roughly 277 KB, and a batch of mixed archives fans out to more sibling
# runs than a batch of one, so this is kept well below the size where that starts
RUNINFO_BATCH = 300
# esearch builds an OR query, efetch takes uids; 150 was measured at 330 KB and about a second
SEARCH_BATCH = 150
# small enough that a truncated answer is very unlikely, used to confirm a run really is absent
VERIFY_BATCH = 20

SLEEP_NO_KEY = 1.0
SLEEP_WITH_KEY = 0.35

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 7

RUN_RE = re.compile(r"^[SED]RR\d+$")
SAMPLE_RE = re.compile(r"^SAM[DEN]A?\d+$")
PROJECT_RE = re.compile(r"^PRJ[DEN][ABJ]\d+$")

# runinfo's 47 columns, by position, since the response carries no header
RUNINFO_COLUMNS = {
    "run": 0,
    "study": 20,
    "bioproject": 21,
    "sample": 24,
    "biosample": 25,
    "taxid": 27,
    "organism": 28,
    "center": 41,
    "submission": 42,
    "consent": 44,
}
RUNINFO_WIDTH = 47

RUN_SCHEMA = {name: pl.Utf8 for name in RUNINFO_COLUMNS}
ATTR_SCHEMA = {
    "biosample": pl.Utf8,
    "attribute_name": pl.Utf8,
    "harmonized": pl.Utf8,
    "value": pl.Utf8,
}


def tidy(text):
    """Collapse the whitespace that XML indentation leaves in attribute values."""
    if text is None:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


# the errors that mean "ask again", as opposed to a malformed request
TRANSPORT_ERRORS = (urllib.error.HTTPError, urllib.error.URLError, http.client.IncompleteRead, TimeoutError)


def eutils(endpoint, params, api_key, sleep, attempts=MAX_ATTEMPTS):
    """POST to an eutils endpoint, backing off on the statuses NCBI uses for overload.

    IncompleteRead is retried like a transport error: NCBI drops long responses mid-stream
    rather than refusing them, so a truncated body is a throttling symptom, not a bad request.
    """
    params = list(params.items()) if isinstance(params, dict) else list(params)
    if api_key:
        params.append(("api_key", api_key))
    data = urllib.parse.urlencode(params, doseq=True).encode()
    request = urllib.request.Request(
        f"{BASE}/{endpoint}.fcgi", data=data, headers={"User-Agent": USER_AGENT}
    )

    delay = 2.0
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                body = response.read()
            time.sleep(sleep)
            return body
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS or attempt == attempts:
                raise
            print(f"    {endpoint} HTTP {exc.code}, retrying in {delay:.0f}s")
        except (urllib.error.URLError, http.client.IncompleteRead, TimeoutError) as exc:
            if attempt == attempts:
                raise
            print(f"    {endpoint} {type(exc).__name__}, retrying in {delay:.0f}s")
        time.sleep(delay)
        delay = min(delay * 2, 30)


def chunked(items, size):
    items = list(items)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def parts_dir(path):
    """Where a stage's per-batch shards live, before they are consolidated into one table."""
    return path.with_suffix(".parts")


def load_done(path, column):
    """The keys already stored, from the consolidated table and from any un-consolidated shards.

    Each batch is written as its own small parquet rather than appended to one growing file. The
    whole-file rewrite that appending needs is quadratic over a run of a thousand batches, and on
    the attribute table it would cost far more than the fetching does.
    """
    done = set()
    if path.exists():
        done |= set(pl.read_parquet(path, columns=[column])[column].to_list())
    shards = sorted(parts_dir(path).glob("part-*.parquet"))
    for shard in shards:
        done |= set(pl.read_parquet(shard, columns=[column])[column].to_list())
    return done


def consolidate(path, key):
    """Fold the shards into the single output table and remove them."""
    shards = sorted(parts_dir(path).glob("part-*.parquet"))
    if not shards:
        return pl.read_parquet(path).height if path.exists() else 0
    frames = ([pl.read_parquet(path)] if path.exists() else []) + [pl.read_parquet(s) for s in shards]
    frame = pl.concat(frames, how="vertical").unique(subset=key, keep="last")
    frame.write_parquet(path)
    for shard in shards:
        shard.unlink()
    try:
        parts_dir(path).rmdir()
    except OSError:
        pass
    return frame.height


def load_missing(path):
    """Keys NCBI did not return. Without this a permanently absent accession is retried forever."""
    if not path.exists():
        return set()
    return set(json.loads(path.read_text(encoding="utf-8")))


def save_missing(path, keys):
    path.write_text(json.dumps(sorted(keys), indent=0), encoding="utf-8")


def append(path, rows, schema, number):
    """Write one batch as its own shard. Deduplication happens once, in consolidate()."""
    directory = parts_dir(path)
    directory.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, schema=schema).write_parquet(directory / f"part-{number:06d}.parquet")
    return len(rows)


# ---------------------------------------------------------------- stage 1: runs


def parse_runinfo(body, wanted):
    """Read runinfo's headerless CSV, keeping only the runs asked for.

    NCBI returns sibling runs from the same study as well, and would silently widen the table if
    the column set ever changed, so each row is checked for width and for a run accession in
    column 0 before its positions are trusted.
    """
    rows, skipped = [], 0
    text = body.decode("utf-8", "replace")
    for fields in csv.reader(io.StringIO(text)):
        if not fields or not fields[0].strip():
            continue
        if fields[0] == "Run":  # a header, if NCBI ever starts sending one
            continue
        if len(fields) != RUNINFO_WIDTH or not RUN_RE.match(fields[0]):
            skipped += 1
            continue
        if fields[0] not in wanted:
            continue
        row = {name: tidy(fields[index]) for name, index in RUNINFO_COLUMNS.items()}
        if row["biosample"] and not SAMPLE_RE.match(row["biosample"]):
            row["biosample"] = None
        if row["bioproject"] and not PROJECT_RE.match(row["bioproject"]):
            row["bioproject"] = None
        rows.append(row)
    return rows, skipped


def runinfo_rows(batch, api_key, sleep):
    """Fetch one runinfo batch, or report that the server would not serve it.

    A server error is never blamed on an accession. NCBI's SRA efetch returns 500 intermittently
    for perfectly good runs - the same accession can answer 200, 200, 500 in consecutive calls -
    so a batch that fails is left for a later pass rather than being recorded as absent. Earlier
    this bisected the batch to find a culprit, which under a random fault simply convicts whichever
    accession happened to be alone when the dice came up 500.

    Returns the rows and the count that did not parse, or None if the batch should be retried.
    """
    try:
        body = eutils(
            "efetch",
            {"db": "sra", "id": ",".join(batch), "rettype": "runinfo", "retmode": "csv"},
            api_key,
            sleep,
        )
    except TRANSPORT_ERRORS as exc:
        print(f"    deferring {len(batch)} runs: {type(exc).__name__}")
        return None

    rows, skipped = parse_runinfo(body, set(batch))

    # A short answer is usually truncation, not absence. NCBI cuts runinfo at row boundaries in
    # multiples of 60 and still returns HTTP 200 with a well-formed body, so a batch of 300 comes
    # back with 240, 180, 120, 60 or 0 of its rows and nothing marks it as incomplete. Taking that
    # at face value condemned 13.8% of this input as absent from SRA, of which a spot check found
    # 27 of 30 present. So anything missing is asked for again in small batches, which are far
    # below the size where truncation happens, and only what is still missing counts as a gap.
    absent = [run for run in batch if run not in {row["run"] for row in rows}]
    unverified = set()
    if absent and len(batch) > VERIFY_BATCH:
        recovered = []
        for part in chunked(absent, VERIFY_BATCH):
            try:
                retry = eutils(
                    "efetch",
                    {"db": "sra", "id": ",".join(part), "rettype": "runinfo", "retmode": "csv"},
                    api_key,
                    sleep,
                )
            except TRANSPORT_ERRORS:
                # the check itself failed, which says nothing about whether the runs exist, so
                # they are left for a later pass rather than being recorded as absent
                unverified.update(part)
                continue
            more, extra = parse_runinfo(retry, set(part))
            recovered.extend(more)
            skipped += extra
        if recovered or unverified:
            print(
                f"    recovered {len(recovered)} of {len(absent)} runs a short answer had omitted"
                + (f", {len(unverified)} left unverified" if unverified else "")
            )
            rows.extend(recovered)

    return rows, skipped, unverified


def stage_runs(runs, out_path, missing_path, api_key, sleep):
    # fold in any shards an interrupted run left behind, so this run's shard numbering starts clean
    consolidate(out_path, "run")
    done = load_done(out_path, "run")
    missing = load_missing(missing_path)
    todo = [run for run in runs if run not in done and run not in missing]
    print(f"stage runs: {len(runs)} total, {len(done)} done, {len(missing)} known missing, {len(todo)} to fetch")
    batches = (len(todo) + RUNINFO_BATCH - 1) // RUNINFO_BATCH
    stored = deferred = 0

    for number, batch in enumerate(chunked(todo, RUNINFO_BATCH), start=1):
        wanted = set(batch)
        result = runinfo_rows(batch, api_key, sleep)
        if result is None:
            deferred += len(batch)
            print(f"  [{number}/{batches}] {len(batch):>4} runs deferred, {stored} this run")
            continue
        rows, skipped, unverified = result

        # a run counts as a real gap in SRA only once a small, trustworthy answer has also left it
        # out; a server error or a failed re-check leaves it for a later pass instead
        absent = wanted - {row["run"] for row in rows} - unverified
        if unverified:
            deferred += len(unverified)
        if absent:
            missing |= absent
            save_missing(missing_path, missing)
        if rows:
            append(out_path, rows, RUN_SCHEMA, number)
        stored += len(rows)
        note = f", {len(absent)} not in SRA" if absent else ""
        note += f", {skipped} unparseable rows" if skipped else ""
        print(f"  [{number}/{batches}] {len(batch):>4} runs -> {len(rows):>4} rows, {stored} this run{note}")

    print(f"  consolidated to {consolidate(out_path, 'run')} rows in {out_path.name}")
    if deferred:
        print(f"  {deferred} runs deferred by server errors; run the stage again to collect them")


ACCESSIONS_URL = "https://ftp.ncbi.nlm.nih.gov/sra/reports/Metadata/SRA_Accessions.tab"

# the columns wanted out of SRA_Accessions.tab, looked up by name from its header rather than by
# position, which is the whole reason this is safer than runinfo
ACCESSION_FIELDS = {
    "run": "Accession",
    "study": "Study",
    "bioproject": "BioProject",
    "sample": "Sample",
    "biosample": "BioSample",
    "center": "Center",
    "submission": "Submission",
    "consent": "Visibility",
    "status": "Status",
    "replaced_by": "ReplacedBy",
}
LOCAL_RUN_SCHEMA = {name: pl.Utf8 for name in ACCESSION_FIELDS}


def stream_lines(source, chunk=8 * 1024 * 1024, attempts=6):
    """Yield the lines of a local file or an HTTP source, resuming a dropped stream by byte range.

    SRA_Accessions.tab is 36 GB and there is no compressed copy, so it is streamed and filtered
    rather than stored - a full download would not fit beside the BioSample dump. The server sends
    Accept-Ranges, so a dropped connection resumes at the last complete line instead of restarting.
    """
    if not str(source).startswith("http"):
        with open(source, "rb") as handle:
            for line in handle:
                yield line.rstrip(b"\n")
        return

    offset, tail, delay = 0, b"", 2.0
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(str(source), headers={"User-Agent": USER_AGENT})
        if offset:
            request.add_header("Range", f"bytes={offset}-")
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                while True:
                    data = response.read(chunk)
                    if not data:
                        if tail:
                            yield tail
                        return
                    offset += len(data)
                    tail += data
                    parts = tail.split(b"\n")
                    tail = parts.pop()
                    for part in parts:
                        yield part
        except TRANSPORT_ERRORS as exc:
            if attempt == attempts:
                raise
            # rewind to the start of the half-read line so the resumed stream stays aligned
            offset -= len(tail)
            tail = b""
            print(f"    stream {type(exc).__name__} at {offset/1024**3:.1f} GiB, resuming in {delay:.0f}s")
            time.sleep(delay)
            delay = min(delay * 2, 30)


def stage_runs_local(runs, source, out_path, missing_path, flush_every=250_000):
    """Map runs to BioSample and BioProject from SRA_Accessions.tab instead of the API.

    One streaming pass replaces the hundreds of efetch calls stage_runs makes, and removes the
    failure that cost the most today: runinfo truncates at row boundaries and still answers 200, so
    a missing row is indistinguishable from a run that is genuinely gone. This file is definitive,
    and its Status and ReplacedBy columns say outright why a run is absent.
    """
    wanted = set(runs)
    print(f"stage runs (local): {len(wanted):,} wanted, streaming {source}")

    index, rows, seen, shard, scanned = None, [], set(), 0, 0
    started = time.time()
    for line in stream_lines(source):
        if index is None:
            names = line.decode("utf-8", "replace").split("\t")
            missing_columns = [c for c in ACCESSION_FIELDS.values() if c not in names]
            if missing_columns:
                raise SystemExit(f"{source} is missing expected columns: {missing_columns}")
            index = {key: names.index(column) for key, column in ACCESSION_FIELDS.items()}
            continue

        scanned += 1
        fields = line.decode("utf-8", "replace").split("\t")
        if len(fields) <= index["replaced_by"]:
            continue
        if fields[index["run"]] not in wanted:
            continue

        row = {}
        for key, position in index.items():
            value = fields[position].strip()
            row[key] = None if value in ("", "-") else value
        if row["biosample"] and not SAMPLE_RE.match(row["biosample"]):
            row["biosample"] = None
        if row["bioproject"] and not PROJECT_RE.match(row["bioproject"]):
            row["bioproject"] = None
        seen.add(row["run"])
        rows.append(row)

        if len(rows) >= flush_every:
            shard += 1
            append(out_path, rows, LOCAL_RUN_SCHEMA, shard)
            rows = []
        if scanned % 20_000_000 == 0:
            print(f"  {scanned/1e6:.0f}M rows scanned, {len(seen):,}/{len(wanted):,} found")

    if rows:
        shard += 1
        append(out_path, rows, LOCAL_RUN_SCHEMA, shard)

    absent = wanted - seen
    if absent:
        save_missing(missing_path, absent)
    total = consolidate(out_path, "run")
    print(
        f"  scanned {scanned:,} rows in {(time.time()-started)/60:.1f} min; "
        f"found {len(seen):,}, absent {len(absent):,}; {total:,} rows in {out_path.name}"
    )


# ---------------------------------------------------------------- stage 2: samples


def parse_biosamples(xml, wanted):
    """Turn a biosample efetch into attribute rows, dropping any sample that was not asked for.

    Returns the accessions actually seen as well, separately from the rows: a sample can be
    returned correctly and carry no Attribute elements at all, and that is a fetched sample with
    no metadata, not a sample NCBI failed to find.
    """
    rows, wrong, seen = [], [], set()
    for sample in ET.fromstring(xml).iter("BioSample"):
        accession = sample.get("accession")
        if accession not in wanted:
            # the namespace substitution this script exists to defend against
            wrong.append(accession)
            continue
        seen.add(accession)
        for attribute in sample.iter("Attribute"):
            name = tidy(attribute.get("attribute_name"))
            harmonized = tidy(attribute.get("harmonized_name"))
            if not (name or harmonized):
                continue
            rows.append(
                {
                    "biosample": accession,
                    "attribute_name": name,
                    "harmonized": harmonized,
                    "value": tidy(attribute.text),
                }
            )
    return rows, wrong, seen


def sample_rows(batch, api_key, sleep):
    """Resolve a batch of BioSample accessions to their attributes, or defer it.

    Accessions are resolved with esearch and only then fetched by uid, because efetch answers an
    accession from another namespace with a different, real sample: SAMEA2046881 comes back as
    SAMN02046881. Every record returned is checked against the batch and a stranger is dropped.

    Returns (rows, wrong, seen, uid count), or None if the server would not serve the batch.
    """
    wanted = set(batch)
    try:
        found = eutils(
            "esearch",
            {
                "db": "biosample",
                "term": " OR ".join(f"{accession}[Accession]" for accession in batch),
                "retmax": len(batch) * 2,
                "retmode": "xml",
            },
            api_key,
            sleep,
        )
        uids = [element.text for element in ET.fromstring(found).iter("Id") if element.text]
        if not uids:
            return [], [], set(), 0
        xml = eutils(
            "efetch",
            {"db": "biosample", "id": ",".join(uids), "rettype": "full", "retmode": "xml"},
            api_key,
            sleep,
        )
    except TRANSPORT_ERRORS as exc:
        print(f"    deferring {len(batch)} samples: {type(exc).__name__}")
        return None

    rows, wrong, seen = parse_biosamples(xml, wanted)
    return rows, wrong, seen, len(uids)


def stage_samples(samples, out_path, missing_path, api_key, sleep):
    consolidate(out_path, ["biosample", "attribute_name", "value"])
    done = load_done(out_path, "biosample")
    missing = load_missing(missing_path)
    todo = [s for s in samples if s not in done and s not in missing]
    print(f"stage samples: {len(samples)} total, {len(done)} done, {len(missing)} known missing, {len(todo)} to fetch")
    batches = (len(todo) + SEARCH_BATCH - 1) // SEARCH_BATCH
    stored = deferred = 0

    for number, batch in enumerate(chunked(todo, SEARCH_BATCH), start=1):
        wanted = set(batch)
        result = sample_rows(batch, api_key, sleep)
        if result is None:
            deferred += len(batch)
            print(f"  [{number}/{batches}] {len(batch):>4} samples deferred, {stored} this run")
            continue
        rows, wrong, seen, uids = result

        # only accessions NCBI never returned are missing; resolved-but-empty ones are done, and
        # are recorded with a placeholder row so a resume does not ask for them again
        absent = wanted - seen
        empty = seen - {row["biosample"] for row in rows}
        rows.extend(
            {"biosample": accession, "attribute_name": None, "harmonized": None, "value": None}
            for accession in sorted(empty)
        )
        if absent:
            missing |= absent
            save_missing(missing_path, missing)
        if rows:
            append(out_path, rows, ATTR_SCHEMA, number)
        stored += len(rows)
        note = f", {len(absent)} not found" if absent else ""
        note += f", {len(empty)} with no attributes" if empty else ""
        note += f", {len(wrong)} wrong-accession records dropped" if wrong else ""
        print(
            f"  [{number}/{batches}] {len(batch):>4} samples -> {uids:>4} uids, "
            f"{len(seen):>4} resolved, {len(rows):>5} attributes, {stored} this run{note}"
        )

    print(f"  consolidated to {consolidate(out_path, ['biosample', 'attribute_name', 'value'])} rows in {out_path.name}")
    if deferred:
        print(f"  {deferred} samples deferred by server errors; run the stage again to collect them")


def stage_samples_local(samples, dump_path, out_path, missing_path, flush_every=250_000):
    """Read the BioSample attributes out of NCBI's full XML dump instead of the API.

    ftp.ncbi.nlm.nih.gov/biosample/biosample_set.xml.gz holds every BioSample, so one streaming
    pass replaces the hundreds of thousands of esearch/efetch calls the network stage needs. It
    also removes every way that stage can go silently wrong: there is no namespace substitution
    because the accession is read from the record itself, no truncated answer to mistake for an
    absent sample, and no rate limit. The same snapshot gives the same output every time.

    Only the samples asked for are kept - the dump holds about 62 million and a typical run wants
    a fraction of a percent - and rows are flushed to shards so memory stays flat.
    """
    consolidate(out_path, ["biosample", "attribute_name", "value"])
    wanted = set(samples)
    print(f"stage samples (local): {len(wanted):,} wanted, reading {dump_path}")

    rows, seen, shard, scanned = [], set(), 0, 0
    started = time.time()
    # the .gz needs no extracting: parsing is the bottleneck at about 57 MiB/s, well under what
    # gzip decompresses at, so streaming it costs nothing and saves 159 GB of disk
    opener = gzip.open if dump_path.suffix == ".gz" else open
    with opener(dump_path, "rb") as handle:
        for _event, element in ET.iterparse(handle, events=("end",)):
            if element.tag != "BioSample":
                continue
            scanned += 1

            # a sample can be listed under more than one accession, so match any of its ids
            found = None
            for candidate in [element.get("accession")] + [
                node.text for node in element.iter("Id") if node.text
            ]:
                if candidate in wanted:
                    found = candidate
                    break

            if found is not None and found not in seen:
                seen.add(found)
                before = len(rows)
                for attribute in element.iter("Attribute"):
                    name = tidy(attribute.get("attribute_name"))
                    harmonized = tidy(attribute.get("harmonized_name"))
                    if not (name or harmonized):
                        continue
                    rows.append(
                        {
                            "biosample": found,
                            "attribute_name": name,
                            "harmonized": harmonized,
                            "value": tidy(attribute.text),
                        }
                    )
                if len(rows) == before:
                    rows.append(
                        {"biosample": found, "attribute_name": None, "harmonized": None, "value": None}
                    )

            element.clear()

            if len(rows) >= flush_every:
                shard += 1
                append(out_path, rows, ATTR_SCHEMA, shard)
                rows = []
            if scanned % 2_000_000 == 0:
                rate = scanned / (time.time() - started)
                print(
                    f"  {scanned/1e6:.0f}M samples scanned, {len(seen):,}/{len(wanted):,} found, "
                    f"{rate:,.0f}/s"
                )

    if rows:
        shard += 1
        append(out_path, rows, ATTR_SCHEMA, shard)

    absent = wanted - seen
    if absent:
        save_missing(missing_path, load_missing(missing_path) | absent)
    total = consolidate(out_path, ["biosample", "attribute_name", "value"])
    print(
        f"  scanned {scanned:,} samples in {(time.time()-started)/60:.0f} min; "
        f"found {len(seen):,}, absent {len(absent):,}; {total:,} rows in {out_path.name}"
    )


# ---------------------------------------------------------------- stage 3: group


def stage_group(runs_path, attrs_path, json_path, parquet_path, examples, all_below):
    """Group the metadata terms by BioProject, with example values, for the labelling prompt."""
    runs = pl.read_parquet(runs_path).filter(
        pl.col("bioproject").is_not_null() & pl.col("biosample").is_not_null()
    )
    attrs = pl.read_parquet(attrs_path)

    # one row per project/sample/term/value; the term is NCBI's harmonized name where it has one,
    # because that is what makes the same field comparable across submitters
    joined = (
        runs.select("bioproject", "biosample")
        .unique()
        .join(attrs, on="biosample", how="inner")
        .with_columns(
            pl.coalesce(pl.col("harmonized"), pl.col("attribute_name")).alias("term")
        )
        .filter(pl.col("term").is_not_null())
    )
    print(f"stage group: {joined['bioproject'].n_unique()} projects, {joined['biosample'].n_unique()} samples")

    per_term = (
        joined.group_by("bioproject", "term")
        .agg(
            pl.col("biosample").n_unique().alias("n_samples"),
            # drop_nulls first: a handful of BioSample records carry an <Attribute> with no text,
            # and a missing value is not a level the model could ever pick as a control. Counting it
            # would also desynchronise this from example_values, which drops nulls too.
            pl.col("value").drop_nulls().n_unique().alias("n_distinct_values"),
            pl.col("value").drop_nulls().alias("values"),
        )
        .sort("bioproject", "n_samples", "term", descending=[False, True, False])
    )

    samples_per_project = (
        joined.group_by("bioproject").agg(pl.col("biosample").n_unique().alias("n_samples"))
    )

    # A control can only be labelled if the control level is actually in the prompt, so for any term
    # with few enough levels to be a plausible experimental factor we send *every* level. Above that
    # the term is a free-text identifier rather than a factor, and a sample of the commonest values
    # is enough to show the model what its vocabulary looks like. values_complete says which it is,
    # so the prompt can tell the model whether the list it sees is exhaustive.
    rows = []
    for row in per_term.iter_rows(named=True):
        counts = Counter(row["values"])
        complete = row["n_distinct_values"] <= all_below
        keep = counts.most_common() if complete else counts.most_common(examples)
        rows.append(
            {
                "bioproject": row["bioproject"],
                "term": row["term"],
                "n_samples": row["n_samples"],
                "n_distinct_values": row["n_distinct_values"],
                "values_complete": complete,
                "example_values": [value for value, _ in keep],
            }
        )

    table = pl.DataFrame(
        rows,
        schema={
            "bioproject": pl.Utf8,
            "term": pl.Utf8,
            "n_samples": pl.Int64,
            "n_distinct_values": pl.Int64,
            "values_complete": pl.Boolean,
            "example_values": pl.List(pl.Utf8),
        },
    )
    table.write_parquet(parquet_path)

    totals = dict(samples_per_project.iter_rows())
    grouped = {}
    for row in rows:
        project = grouped.setdefault(
            row["bioproject"], {"n_samples": totals.get(row["bioproject"], 0), "terms": []}
        )
        project["terms"].append(
            {
                "term": row["term"],
                "n_samples": row["n_samples"],
                "n_distinct_values": row["n_distinct_values"],
                "values_complete": row["values_complete"],
                "example_values": row["example_values"],
            }
        )
    json_path.write_text(json.dumps(grouped, indent=2, sort_keys=True), encoding="utf-8")

    term_counts = Counter(row["term"] for row in rows)
    print(f"  {table.height} project/term pairs, {len(term_counts)} distinct terms")
    print(f"  most widespread terms: {term_counts.most_common(8)}")
    complete = sum(1 for row in rows if row["values_complete"])
    print(f"  {complete} of {len(rows)} pairs carry every level ({complete / len(rows):.1%})")
    print(f"  wrote {parquet_path.name} and {json_path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dataset_argument(parser)
    parser.add_argument("--input", default=None, help="MWAS input CSV (default <data>/<Virus>.csv)")
    parser.add_argument(
        "--stage",
        choices=["runs", "runs-local", "samples", "samples-local", "group", "all"],
        default="all",
    )
    parser.add_argument(
        "--accessions",
        default=ACCESSIONS_URL,
        help="SRA_Accessions.tab, as a URL to stream or a local path",
    )
    parser.add_argument(
        "--dump", default=None, help="biosample_set.xml, to use instead of the API for stage 2"
    )
    parser.add_argument("--limit", type=int, default=None, help="only the first N runs, for a trial")
    parser.add_argument("--examples", type=int, default=5, help="example values kept per term")
    parser.add_argument(
        "--all-below",
        type=int,
        default=25,
        help="send every level for terms with at most this many distinct values",
    )
    parser.add_argument("--api-key", default=os.environ.get("NCBI_API_KEY"))
    args = parser.parse_args()

    dataset = from_args(args)
    sleep = SLEEP_WITH_KEY if args.api_key else SLEEP_NO_KEY

    input_path = Path(args.input) if args.input else dataset.path(f"{dataset.virus.capitalize()}.csv")
    runs_path = dataset.path("run_to_sample.parquet")
    attrs_path = dataset.path("biosample_attributes.parquet")
    runs_missing = dataset.path("run_to_sample.missing.json")
    attrs_missing = dataset.path("biosample_attributes.missing.json")

    if args.stage in ("runs", "runs-local", "all"):
        if not input_path.exists():
            parser.error(f"{input_path} not found; pass --input")
        runs = pl.read_csv(input_path, columns=["accession"])["accession"].unique().sort().to_list()
        runs = [run for run in runs if RUN_RE.match(run)]
        if args.limit:
            runs = runs[: args.limit]
        if args.stage == "runs-local":
            stage_runs_local(runs, args.accessions, runs_path, runs_missing)
        else:
            stage_runs(runs, runs_path, runs_missing, args.api_key, sleep)

    if args.stage in ("samples", "samples-local", "all"):
        if not runs_path.exists():
            parser.error(f"{runs_path} not found; run --stage runs first")
        samples = (
            pl.read_parquet(runs_path, columns=["biosample"])["biosample"]
            .drop_nulls()
            .unique()
            .sort()
            .to_list()
        )
        if args.stage == "samples-local" or (args.dump and args.stage == "all"):
            if not args.dump:
                parser.error("--stage samples-local needs --dump path/to/biosample_set.xml")
            stage_samples_local(samples, Path(args.dump), attrs_path, attrs_missing)
        else:
            stage_samples(samples, attrs_path, attrs_missing, args.api_key, sleep)

    if args.stage in ("group", "all"):
        if not attrs_path.exists():
            parser.error(f"{attrs_path} not found; run --stage samples first")
        stage_group(
            runs_path,
            attrs_path,
            dataset.output("bioproject_metadata_terms.json"),
            dataset.path("bioproject_metadata_terms.parquet"),
            args.examples,
            args.all_below,
        )


if __name__ == "__main__":
    main()
