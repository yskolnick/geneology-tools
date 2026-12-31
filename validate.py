"""Validate evidence graphs locally. Never include field values in diagnostics."""
import csv
import sys
from pathlib import Path
from graphlib import CycleError, TopologicalSorter


class Invalid(ValueError):
    pass


def rows(root, filename, header):
    with (root / filename).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != header.split(","):
            raise Invalid(f"{filename}: unexpected header")
        seen = set()
        for number, row in enumerate(reader, 2):
            where = f"{filename} row {number}"
            if len(row) != len(header.split(",")) or any(not x.strip() or x != x.strip() for x in row):
                raise Invalid(f"{where}: missing, extra or untrimmed field")
            key = tuple(row[:2]) if filename == "parents.csv" else row[0]
            if key in seen or "|" in row[0]:
                raise Invalid(f"{where}: duplicate key or invalid identifier")
            seen.add(key)
            yield where, row
        if not seen:
            raise Invalid(f"{filename}: no data rows")


def validate(root):
    sources = dict(row for _, row in rows(root, "sources.csv", "id,origin"))
    claims = set()
    statuses = {"reported", "observed", "inferred", "open", "corroborated"}
    for loc, (ident, status, refs) in rows(root, "claims.csv", "id,status,sources"):
        ids = refs.split("|")
        if status not in statuses:
            raise Invalid(f"{loc}: unknown status")
        if len(ids) != len(set(ids)) or not set(ids) <= sources.keys():
            raise Invalid(f"{loc}: duplicate or missing source")
        if status == "corroborated" and len({sources[key] for key in ids}) < 2:
            raise Invalid(f"{loc}: need two independent origins")
        claims.add(ident)
    graph = TopologicalSorter()
    for loc, (parent, child, claim) in rows(root, "parents.csv", "parent,child,claim"):
        if claim not in claims or "|" in child:
            raise Invalid(f"{loc}: unknown claim or invalid identifier")
        graph.add(child, parent)
    try:
        list(graph.static_order())
    except CycleError:
        raise Invalid("parents.csv: ancestry cycle") from None


def main(args):
    if len(args) != 1:
        print("Usage: python validate.py DIRECTORY", file=sys.stderr)
        return 1
    try:
        validate(Path(args[0]))
    except Invalid as exc:
        print(exc, file=sys.stderr)
        return 1
    except (OSError, UnicodeError, csv.Error):
        print("Cannot read input. Check files and CSV encoding.", file=sys.stderr)
        return 1
    print("Evidence structure checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
