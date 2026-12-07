"""Which virus family the pipeline is running on, and where its data lives.

Every notebook and script in this folder reads one dataset at a time. A dataset is a virus family: its MWAS
results and every intermediate table live together in data/<name>/, so two families never overwrite each other.

In a notebook, take the dataset from the top and build paths from it:

    import sys; sys.path.append("..")
    from dataset import use

    DATASET = use()                      # whatever MWAS_DATASET says, else totiviridae
    DATA, VIRUS = DATASET.data_dir, DATASET.virus

    df = pl.read_parquet(DATA / "results.parquet")

To switch families, either pass the name once at the top of the notebook, `use("narnaviridae")`, or set
MWAS_DATASET in the environment before starting the kernel and leave every notebook untouched. `use` remembers
the choice for the rest of the session, so pipeline_funnel and anything else asking `current()` agrees with it.

In a command line script, take it from an argument:

    parser = argparse.ArgumentParser()
    add_dataset_argument(parser)
    dataset = from_args(parser.parse_args())

usage: python dataset.py            # print the known datasets and which one is current
"""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# the datasets the pipeline knows about, as name -> the family's name as it should read inside an LLM prompt or
# an axis label. The name is also the folder under data/ and the prefix of the viewer dataset
KNOWN = {
    "totiviridae": "totiviridae",
    "narnaviridae": "narnaviridae",
    "coronaviridae": "coronaviridae",
}

DEFAULT = "totiviridae"
ENV_VAR = "MWAS_DATASET"

# set by use(), read by current(); None until something asks
_current = None


@dataclass(frozen=True)
class Dataset:
    """One virus family: its name, how to write it in prose, and the folders holding its tables."""

    name: str
    virus: str

    @property
    def data_dir(self):
        """data/<name>/, holding results.parquet and every table the pipeline derives from it."""
        return ROOT / "data" / self.name

    @property
    def outputs_dir(self):
        """outputs/<name>/, holding the exported CSVs, text summaries and the funnel."""
        return ROOT / "outputs" / self.name

    @property
    def funnel_path(self):
        return self.outputs_dir / "pipeline_funnel.csv"

    def path(self, filename):
        """A file inside this dataset's data folder."""
        return self.data_dir / filename

    def output(self, filename):
        """A file inside this dataset's outputs folder, whose folder is created if it is missing."""
        self.outputs_dir.mkdir(parents=True, exist_ok=True)
        return self.outputs_dir / filename

    def viewer_name(self, suffix="hypotheses"):
        """The dataset name shown in the MwasGraphViz dropdown, one per family and per export."""
        return f"{self.name}-{suffix}"

    def __str__(self):
        return self.name


def build(name):
    """The dataset called `name`, whether or not it is in KNOWN."""
    name = str(name).strip().lower()
    if not name:
        raise ValueError("dataset name is empty")
    # an unregistered name still works, so a new family only needs a data/<name>/results.parquet to get going
    return Dataset(name=name, virus=KNOWN.get(name, name))


def use(name=None):
    """Choose the dataset for the rest of this session and return it.

    With no name it falls back to $MWAS_DATASET, then to DEFAULT. Calling it again replaces the choice.
    """
    global _current
    _current = build(name if name is not None else os.environ.get(ENV_VAR) or DEFAULT)
    # a typo like "narnaviridiae" would otherwise only surface as a missing parquet much later
    if not _current.data_dir.is_dir():
        print(f"warning: {_current.data_dir} does not exist; known datasets are {', '.join(KNOWN)}")
    return _current


def current():
    """The dataset in use, resolved from the environment the first time it is asked for."""
    return _current if _current is not None else use()


def add_dataset_argument(parser, flag="--dataset"):
    """Add the dataset flag to an argparse parser."""
    parser.add_argument(
        flag,
        default=None,
        help=f"virus family to run on: {', '.join(KNOWN)} (default ${ENV_VAR}, else {DEFAULT})",
    )
    return parser


def from_args(args):
    """The dataset named by a parsed --dataset, honouring the environment when it was not given."""
    return use(getattr(args, "dataset", None))


def main():
    active = current()
    for name, virus in KNOWN.items():
        dataset = build(name)
        mark = "*" if name == active.name else " "
        exists = "" if dataset.path("results.parquet").exists() else "   (no results.parquet)"
        print(f" {mark} {name:<16} prose name {virus!r}  {dataset.data_dir}{exists}")
    print(f"\n* current, from ${ENV_VAR}" if os.environ.get(ENV_VAR) else f"\n* current, the default")


if __name__ == "__main__":
    main()
