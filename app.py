#!/usr/bin/env python3
"""Entry point.

  python3 app.py serve [--port 8000]     start the web platform
  python3 app.py analyze FILE            print a Markdown report
  python3 app.py analyze FILE --lang ar  Arabic report
  python3 app.py demo                    analyse the synthetic sample
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.analyzer import analyze, load_table
from src.report import markdown_report
from src.sample_data import make_sample
from src.server import serve


def main():
    parser = argparse.ArgumentParser(description="AI Data Analyst Platform")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_serve = sub.add_parser("serve")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)
    p_an = sub.add_parser("analyze")
    p_an.add_argument("file")
    p_an.add_argument("--lang", choices=["en", "ar"], default="en")
    p_demo = sub.add_parser("demo")
    p_demo.add_argument("--lang", choices=["en", "ar"], default="en")
    args = parser.parse_args()

    if args.cmd == "serve":
        serve(args.host, args.port)
    elif args.cmd == "analyze":
        path = Path(args.file)
        df = load_table(path.name, path.read_bytes())
        print(markdown_report(analyze(df, path.name), args.lang))
    elif args.cmd == "demo":
        print(markdown_report(analyze(make_sample(), "sample_sales_synthetic.csv"), args.lang))


if __name__ == "__main__":
    main()
