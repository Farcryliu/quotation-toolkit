"""Command line entry point for the Python package."""

import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import sys

from . import ModelError, analyze, demo_report, discover_models, report_schema, write_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Extract quotations and export a versioned JSON report.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Use the bundled data without network access.")
    mode.add_argument("--list-models", action="store_true", help="Query the selected API for model IDs.")
    mode.add_argument("--schema", action="store_true", help="Print the report JSON Schema.")
    mode.add_argument("--input-json", type=Path, help="Read an array of article objects from a UTF-8 JSON file.")
    parser.add_argument("texts", nargs="*", type=Path, help="One or more UTF-8 .txt articles.")
    parser.add_argument("--provider", choices=("openai", "deepseek", "school", "custom"), default="custom")
    parser.add_argument("--base-url", default="", help="Base URL for a custom Chat Completions service.")
    parser.add_argument("--model", default="", help="Chat model ID, required when multiple models are available.")
    parser.add_argument("-o", "--output", type=Path, help="Write JSON here instead of stdout.")
    args = parser.parse_args(argv)
    if args.texts and (args.demo or args.list_models or args.schema or args.input_json):
        parser.error("Select either the command option or the .txt inputs.")
    try:
        if args.schema:
            report = report_schema()
        elif args.demo:
            report = demo_report()
        else:
            if not args.list_models and not args.input_json and not args.texts:
                parser.error("Supply .txt files, --input-json, --demo, --list-models or --schema.")
            key = os.environ.get("QUOTATION_API_KEY", "")
            if not key and sys.stdin.isatty():
                key = getpass("Model API key: ")
            if args.list_models:
                report = discover_models(key, provider=args.provider, base_url=args.base_url)
            else:
                articles = (json.loads(args.input_json.read_text(encoding="utf-8-sig")) if args.input_json else
                            [{"title": path.stem, "text": path.read_text(encoding="utf-8-sig")} for path in args.texts])
                report = analyze(articles, api_key=key, provider=args.provider, base_url=args.base_url, model=args.model)
        if args.output:
            write_report(report, args.output)
        else:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report.get("summary", {}).get("articles_failed", 0) else 0
    except (ValueError, OSError, ModelError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
