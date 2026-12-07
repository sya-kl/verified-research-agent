"""Run verified research without starting LangGraph Studio."""
import argparse
from pathlib import Path

from dotenv import load_dotenv

from ollama_deep_researcher.verified_graph import graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--reference", action="append", default=[], help="Python official documentation URL")
    parser.add_argument("--focus", action="append", default=[], help="Technical identifier to cover")
    parser.add_argument("--output", type=Path, help="Write the Markdown report to a file")
    args = parser.parse_args()
    load_dotenv(".env", encoding="utf-8-sig")
    result = graph.invoke({
        "research_topic": args.question, "reference_urls": args.reference, "focus_terms": args.focus,
    })
    report = result["running_summary"]
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
