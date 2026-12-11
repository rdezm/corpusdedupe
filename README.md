# corpusdedupe

Find paragraphs that say almost the same thing and keep only the first copy.
Shingling is cheap, deterministic, and needs nothing beyond the Python standard library.

```console
$ python -m corpusdedupe corpus/ --shingle 5 --threshold 0.9
corpus/ssh-notes.md#3 ~ corpus/ssh-notes.md#1 (1.000)
corpus/faq.md#7 ~ corpus/ssh-notes.md#1 (0.917)
kept 41 paragraphs, 2 near-duplicates, 6 too short
```

Clone it and run it in place:

```console
$ git clone https://github.com/rdezm/corpusdedupe
$ cd corpusdedupe
$ python -m corpusdedupe corpus/ --shingle 5 --threshold 0.9
```

## How it works

1. Every `.md`, `.txt` and `.rst` file below the corpus directory is read as UTF-8 text.
2. Blank lines split a document into paragraphs; each paragraph is lowercased and tokenized on word characters.
3. A sliding window of `--shingle` tokens becomes one BLAKE2b hash, so a paragraph is a set of hashes.
4. Paragraphs that share at least one shingle are compared with the Jaccard index. A score at or above `--threshold` marks the paragraph as a duplicate of the first copy seen.
5. The first copy is written to a sqlite index so the next run does not report it again.

Order matters: files are visited in sorted path order, and paragraphs inside a file
are numbered from zero. The earliest paragraph wins.

## Options

| Flag | Default | Meaning |
| --- | --- | --- |
| `corpus` | required | Directory to scan, walked recursively |
| `-k`, `--shingle` | `5` | Tokens per shingle window |
| `-t`, `--threshold` | `0.9` | Jaccard score that counts as a duplicate |
| `--db` | `<corpus>/.corpusdedupe.db` | Where the sqlite index lives |
| `--json` | off | Write the full report as JSON |
| `--quiet` | off | Print only the summary line |

Exit status is `0` for a completed scan and `2` for a bad flag or a missing corpus directory.

## Output format

The JSON report is a single object:

```json
{
  "corpus": "corpus",
  "shingle": 5,
  "threshold": 0.9,
  "kept": 41,
  "duplicates": [
    {
      "path": "ssh-notes.md",
      "paragraph": 3,
      "duplicate_of": { "path": "ssh-notes.md", "paragraph": 1 },
      "similarity": 1.0
    }
  ],
  "skipped": 6,
  "indexed": 41
}
```

## Project layout

```
corpusdedupe/dedupe.py   tokenizing, shingling, Jaccard
corpusdedupe/store.py    sqlite index and candidate lookup
corpusdedupe/cli.py      argparse front end and report writing
tests/test_dedupe.py     unittest coverage
```

## Development and tests

```console
$ python -m unittest discover -s tests -v
```

## Limitations

- Shingles are exact, so reordered sentences inside a paragraph lower the score quickly.
- The index is append-only. Delete the sqlite file to rescan from scratch.
- Paragraphs shorter than `--shingle` tokens produce no hashes and are skipped, not reported.
