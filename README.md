# corpusdedupe

Scan a text corpus and flag paragraphs that repeat almost the same content.
Paragraphs are split on blank lines, tokenized, and compared as sets of
shingle hashes, so near copies collapse to one kept paragraph.

Planned entry point:

```console
$ python -m corpusdedupe corpus/ --shingle 5 --threshold 0.9
```

Only the Python standard library is used.
