# geneology-tools

An offline Python validator for genealogy evidence tables. It checks source references, duplicate identifiers, circular parentage and claims of independent support. It does not decide whether a historical assertion is true.

## Try it

Use Python 3.10 or later. No external packages or network access are needed.

```sh
python validate.py example
python -m unittest -v
```

The example uses invented IDs only. To check real data, keep it outside this checkout and pass the path to its directory to the validator. Errors identify rows without echoing field values.

## Tables

Use UTF-8 CSV files with the exact headers in the example.

| File | Fields | Meaning |
| --- | --- | --- |
| sources.csv | id,origin | Assign the same origin to an original and all its derivatives. |
| claims.csv | id,status,sources | Status is observed, reported, inferred, open or corroborated. Separate source IDs with a vertical bar. |
| parents.csv | parent,child,claim | Give each directed parent-child edge an existing claim ID. |

An observed claim describes a record directly. Reported means attributed testimony. Inferred marks an interpretation. Open marks an unresolved question. Corroborated requires references from at least two different origins. Distinct origin codes are an editorial judgment. Two records copied from one account do not supply independent support.

All parent edges must form an acyclic graph. Model competing hypotheses in separate datasets. The process returns 0 on success and 1 on invalid input.

## Privacy

Do not submit personal records, debug dumps, real names, source images or family trees in commits, issues or pull requests. Reproduce problems with invented IDs. The ignore file is a convenience and cannot guarantee confidentiality.

MIT licensed. See [LICENSE](LICENSE).
