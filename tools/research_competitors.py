"""
Research competitors for a given business using Tavily web search.

Usage:
  python tools/research_competitors.py \
    --business-name "Pawsome Organics" \
    --business-description "Organic dog food subscription boxes for health-conscious pet owners" \
    --output .tmp/competitor_raw.json

Requires: TAVILY_API_KEY in .env
"""

import argparse
import json
import os
import sys

from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()


def extract_category(business_description: str, business_name: str) -> str:
    """Pull a short category phrase for search queries (first ~6 meaningful words)."""
    words = business_description.lower().replace(business_name.lower(), "").split()
    stopwords = {"a", "an", "the", "and", "or", "for", "of", "with", "in", "on", "to", "is", "we", "our", "i"}
    keywords = [w for w in words if w not in stopwords and len(w) > 2]
    return " ".join(keywords[:6])


def search(client: TavilyClient, query: str, max_results: int = 5) -> list[dict]:
    try:
        response = client.search(query=query, max_results=max_results, search_depth="advanced")
        return response.get("results", [])
    except Exception as e:
        print(f"[warn] Search failed for '{query}': {e}", file=sys.stderr)
        return []


def research_competitors(
    business_name: str,
    business_description: str,
    known_competitors: list[str],
    output_path: str,
):
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        print("[error] TAVILY_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    client = TavilyClient(api_key=api_key)
    category = extract_category(business_description, business_name)
    print(f"[info] Searching category: '{category}'")

    # 1. Discover competitor names
    discovery_results = search(client, f"{category} competitors top companies 2024", max_results=7)

    # 2. Broad market trends
    trend_results = search(client, f"{category} market trends industry analysis 2024", max_results=5)

    # 3. Per-competitor deep dives (known + any mentioned in discovery results)
    mentioned = set(c.lower() for c in known_competitors)
    for r in discovery_results:
        # Heuristic: snippets often mention competitor names in the first sentence
        snippet = (r.get("title", "") + " " + r.get("content", ""))[:300]
        for word in snippet.split():
            if len(word) > 4 and word[0].isupper() and word.lower() != business_name.lower():
                mentioned.add(word.lower())

    # Use the user-supplied known competitors first; limit total deep dives to 5
    deep_dive_targets = known_competitors[:5] if known_competitors else []
    deep_dive_results = {}
    for competitor in deep_dive_targets:
        results = search(client, f"{competitor} reviews strengths weaknesses customer feedback", max_results=4)
        deep_dive_results[competitor] = results
        print(f"[info] Researched: {competitor}")

    output = {
        "business_name": business_name,
        "business_description": business_description,
        "category": category,
        "known_competitors": known_competitors,
        "discovery_results": discovery_results,
        "trend_results": trend_results,
        "deep_dive_results": deep_dive_results,
    }

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    total_results = len(discovery_results) + len(trend_results) + sum(len(v) for v in deep_dive_results.values())
    print(f"[ok] Research saved to {output_path} ({total_results} search results total)")


def main():
    parser = argparse.ArgumentParser(description="Research competitors via Tavily web search")
    parser.add_argument("--business-name", required=True)
    parser.add_argument("--business-description", required=True)
    parser.add_argument("--competitors", default="",
                        help="Comma-separated list of known competitors to deep-dive")
    parser.add_argument("--output", default=".tmp/competitor_raw.json")
    args = parser.parse_args()

    known = [c.strip() for c in args.competitors.split(",") if c.strip()]
    research_competitors(args.business_name, args.business_description, known, args.output)


if __name__ == "__main__":
    main()
