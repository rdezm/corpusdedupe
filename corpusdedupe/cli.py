"""Command line entry point for the corpus near-deduper."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .dedupe import iter_documents, jaccard, read_paragraphs, shingle_hashes, tokenize
from .store import Index

DEFAULT_DB = ".corpusdedupe.db"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corpusdedupe",
        description="Flag near-duplicate paragraphs using shingle hashes.",
    )
    parser.add_argument("corpus", type=Path, help="directory of .md, .txt or .rst files")
    parser.add_argument(
        "-k",
        "--shingle",
        type=int,
        default=5,
        metavar="N",
        help="tokens per shingle window (default: 5)",
    )
    parser.add_argument(
        "-t",
        "--threshold",
        type=float,
        default=0.9,
        metavar="F",
        help="Jaccard score that counts as a duplicate (default: 0.9)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help=f"sqlite index path (default: <corpus>/{DEFAULT_DB})",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        type=Path,
        default=None,
        help="write the full report as JSON to this path",
    )
    parser.add_argument("--quiet", action="store_true", help="only print the summary line")
    return parser


def check_args(args: argparse.Namespace) -> str | None:
    if args.shingle < 1:
        return "shingle size must be at least 1"
    if not 0.0 < args.threshold <= 1.0:
        return "threshold must be in the range (0, 1]"
    if not args.corpus.is_dir():
        return f"corpus directory not found: {args.corpus}"
    return None


def scan(args: argparse.Namespace) -> dict:
    db_path = args.db or args.corpus / DEFAULT_DB
    index = Index.open(db_path)
    duplicates: list[dict] = []
    kept = 0
    skipped = 0
    try:
        for path in iter_documents(args.corpus):
            rel = path.relative_to(args.corpus).as_posix()
            for para_index, text in read_paragraphs(path):
                shingles = shingle_hashes(tokenize(text), args.shingle)
                if not shingles:
                    skipped += 1
                    continue
                match = None
                for candidate in index.candidates(shingles):
                    score = jaccard(shingles, index.shingles_for(candidate))
                    if score >= args.threshold:
                        match = (candidate, score)
                        break
                if match is None:
                    index.add(rel, para_index, text[:80], shingles)
                    kept += 1
                    continue
                candidate, score = match
                origin_path, origin_index, _ = index.lookup(candidate)
                duplicates.append(
                    {
                        "path": rel,
                        "paragraph": para_index,
                        "duplicate_of": {"path": origin_path, "paragraph": origin_index},
                        "similarity": round(score, 4),
                    }
                )
        index.commit()
        indexed = index.count()
    finally:
        index.close()
    return {
        "corpus": str(args.corpus),
        "shingle": args.shingle,
        "threshold": args.threshold,
        "kept": kept,
        "duplicates": duplicates,
        "skipped": skipped,
        "indexed": indexed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    problem = check_args(args)
    if problem:
        parser.error(problem)
    report = scan(args)
    if not args.quiet:
        for item in report["duplicates"]:
            origin = item["duplicate_of"]
            print(
                f"{item['path']}#{item['paragraph']} ~ "
                f"{origin['path']}#{origin['paragraph']} ({item['similarity']:.3f})"
            )
    print(
        f"kept {report['kept']} paragraphs, "
        f"{len(report['duplicates'])} near-duplicates, {report['skipped']} too short"
    )
    if args.json_path:
        args.json_path.write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
