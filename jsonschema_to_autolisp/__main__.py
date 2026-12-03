from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema.exceptions import SchemaError

from . import generate
from .naming import SEPARATORS

VERSION = "0.1.0"


def _read_schema(path: str) -> tuple[object, str, str]:
    if path == "-":
        return json.load(sys.stdin), "<stdin>", "urn:root"

    schema_path = Path(path)
    with schema_path.open(encoding="utf-8") as handle:
        schema = json.load(handle)

    return schema, schema_path.name, schema_path.resolve().as_uri()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jsc2lsp",
        description=(
            "Generate read-only AutoLISP accessors from a JSON Schema. "
            "Objects are dotted alists, arrays are lists, and JSON atoms are "
            "represented by 'true, 'false and 'null."
        ),
    )
    parser.add_argument("schema", help="JSON Schema file, or - to read stdin.")
    parser.add_argument(
        "-o",
        "--output",
        help="Output .lsp file. Defaults to stdout.",
    )
    parser.add_argument(
        "--separator",
        choices=SEPARATORS,
        default=":",
        help=(
            "Separator used in generated accessor names (default: ':'). "
            "Use --separator=- for a hyphen."
        ),
    )
    parser.add_argument(
        "--no-runtime",
        action="store_true",
        help="Do not embed the jsc-* runtime helpers in the output.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {VERSION}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        schema, source_name, base_uri = _read_schema(args.schema)
        output = generate(
            schema,
            separator=args.separator,
            source_name=source_name,
            base_uri=base_uri,
            include_runtime=not args.no_runtime,
        )
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 1
    except SchemaError as exc:
        print(f"error: invalid JSON Schema: {exc.message}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        if args.output and args.output != "-":
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
