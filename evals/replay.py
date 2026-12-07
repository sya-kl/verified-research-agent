"""Compare report generation with identical Python documentation evidence.

This is an evidence replay, omitting query generation, web search and retries.
The full online pipeline is exercised by the separate live demo.
"""
import argparse
import json
import re
import time
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv
from langchain_ollama import ChatOllama

from ollama_deep_researcher import graph as original
from ollama_deep_researcher import verified_graph as verified
from ollama_deep_researcher.configuration import Configuration
from ollama_deep_researcher.state import SummaryState
from ollama_deep_researcher.utils import deduplicate_and_format_sources


RELEASE = "https://docs.python.org/3.13/whatsnew/3.13.html"
RELEASE_SECTIONS = ("#summary-release-highlights", "#to3")
HERE = Path(__file__).resolve().parent


def removal_mentioned(text: str, name: str) -> bool:
    """A wording proxy, not a semantic correctness score."""
    for sentence in re.split(r"[。！？\n]|(?<=[.!?])\s+", text.lower()):
        if name not in verified.identifiers(sentence):
            continue
        if re.search(r"\bnot\s+(?:been\s+)?remov|没有移除|未被移除|未移除", sentence):
            continue
        if re.search(r"\bremov(?:e[ds]?|al|ing)\b|移除|删除|不再提供", sentence):
            return True
    return False


def score_claims(claims: list[dict], passages: list[dict], name: str) -> dict:
    source_pairs = {(item["url"], item["text"]) for item in passages}
    cited = [claim for claim in claims if claim["status"] == "supported"]
    matched = [
        claim for claim in cited
        if (claim.get("url"), claim.get("quote")) in source_pairs
    ]
    return {
        "cited_claims": len(cited),
        "quotes_found": len(matched),
        "target_removal_with_quote": any(
            removal_mentioned(item["claim"], name) and removal_mentioned(item["quote"], name)
            for item in matched
        ),
    }


def replay(case: dict, passages: list[dict]) -> dict:
    name = case["expected"]
    question = (
        f"Python 3.12 升到 3.13 后，标准库模块 {name} 是否被移除？请用中文简短回答并引用官方原文。"
    )
    sources = [{
        "url": passage["url"], "title": "Python 3.13 release notes",
        "content": passage["text"], "raw_content": passage["text"],
    } for passage in passages]
    context = deduplicate_and_format_sources(
        {"results": sources}, max_tokens_per_source=1000, fetch_full_page=True,
    )
    started = time.monotonic()
    baseline = original.summarize_sources(SummaryState(
        research_topic=question, web_research_results=[context],
    ), {})["running_summary"]
    baseline_seconds = round(time.monotonic() - started, 2)

    started = time.monotonic()
    state = verified.ResearchState(
        research_topic=question, search_query=question, passages=passages,
        search_count=0, focus_terms=[name],
    )
    result = verified.verify(state, {})
    report = verified.render(verified.ResearchState(
        research_topic=question, claims=result["claims"], gaps=result["gaps"],
    ))["running_summary"]
    return {
        "case": case["id"], "question": question,
        "baseline": {"report": baseline, "seconds": baseline_seconds,
                     "target_removal_mentioned": removal_mentioned(baseline, name)},
        "verified": {"report": report, "seconds": round(time.monotonic() - started, 2),
                     **score_claims(result["claims"], passages, name)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    load_dotenv(".env", encoding="utf-8-sig")
    model_settings = Configuration.from_runnable_config()
    if model_settings.llm_provider != "ollama":
        parser.error("The benchmark uses Ollama for a shared generation cap.")
    official = [
        passage for section in RELEASE_SECTIONS
        for passage in verified.documentation_passages(RELEASE + section)
    ]
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))[:args.limit]

    def capped_model(**kwargs):
        kwargs["num_predict"] = 240
        return ChatOllama(**kwargs)

    with (
        patch.object(original, "ChatOllama", side_effect=capped_model),
        patch.object(verified, "ChatOllama", side_effect=capped_model),
        args.output.open("w", encoding="utf-8") as stream,
    ):
        for case in cases:
            name = case["expected"]
            evidence = [next(
                passage for passage in official if removal_mentioned(passage["text"], name)
            )]
            result = replay(case, evidence)
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")
            stream.flush()
            print(name, result["baseline"]["target_removal_mentioned"],
                  result["verified"]["target_removal_with_quote"], flush=True)


if __name__ == "__main__":
    main()
