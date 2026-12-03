"""Point d'entrée en ligne de commande de jsonschema-to-autolisp."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema.exceptions import SchemaError

from . import generate
from .compiler import SEPARATORS, Schema

VERSION = "0.1.0"


def _read_schema(path: str) -> tuple[Schema, str, str]:
    """Lit un schéma depuis un fichier ou depuis l'entrée standard."""
    if path == "-":
        return json.load(sys.stdin), "<stdin>", "urn:root"

    schema_path = Path(path)
    with schema_path.open(encoding="utf-8") as handle:
        schema = json.load(handle)

    return schema, schema_path.name, schema_path.resolve().as_uri()


def _build_parser() -> argparse.ArgumentParser:
    """Construit le parseur d'arguments."""
    parser = argparse.ArgumentParser(
        prog="jsc2lsp",
        description=(
            "Génère des accesseurs AutoLISP en lecture seule depuis un JSON "
            "Schema. Les objets sont des alists pointées, les tableaux des "
            "listes, et les atomes JSON sont 'true, 'false et 'null."
        ),
    )
    parser.add_argument("schema", help="Fichier JSON Schema, ou - pour stdin.")
    parser.add_argument(
        "-o",
        "--output",
        help="Fichier .lsp de sortie (défaut : stdout).",
    )
    parser.add_argument(
        "--separator",
        choices=SEPARATORS,
        default=":",
        help="Séparateur des noms (défaut : ':'). Utiliser --separator=- pour '-'.",
    )
    parser.add_argument(
        "--no-runtime",
        action="store_true",
        help="Ne pas inclure les helpers jsc-* du runtime.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {VERSION}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Exécute la commande et retourne un code de sortie."""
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
        print(f"erreur : {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"erreur : JSON invalide : {exc}", file=sys.stderr)
        return 1
    except SchemaError as exc:
        print(f"erreur : JSON Schema invalide : {exc.message}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return 1

    try:
        if args.output and args.output != "-":
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
    except OSError as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
