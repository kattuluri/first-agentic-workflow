"""
Analyze competitive research data and produce a structured gap analysis using Claude.

Usage:
  python tools/analyze_competitive_gap.py \
    --research-file .tmp/competitor_raw.json \
    --business-name "Pawsome Organics" \
    --business-description "Organic dog food subscription boxes for health-conscious pet owners" \
    --output .tmp/analysis.json

Requires: ANTHROPIC_API_KEY in .env
"""

import argparse
import json
import os
import re
import sys
from datetime import date

import anthropic
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """\
You are a senior business strategist specializing in competitive intelligence.
Your task is to analyze web research about a company's competitors and return a structured JSON report.

Return ONLY valid JSON — no markdown fences, no explanation, no preamble. The JSON must follow this exact schema:

{
  "business_name": "string",
  "analysis_date": "YYYY-MM-DD",
  "executive_summary": "2-3 sentence summary of the competitive landscape and the single most important insight",
  "competitors": [
    {
      "name": "string",
      "positioning": "one sentence describing their market position",
      "strengths": ["string", "string", "string"],
      "weaknesses": ["string", "string"]
    }
  ],
  "market_patterns": ["string — capability or norm all top competitors share"],
  "gaps_and_opportunities": ["string — specific unmet need or market gap"],
  "priority_recommendations": [
    {
      "rank": 1,
      "recommendation": "short action title",
      "rationale": "2-3 sentences explaining why this will create competitive advantage"
    }
  ],
  "sources": ["url1", "url2"]
}

Rules:
- Include 3-6 competitors, 3-6 market patterns, 3-5 gaps, 3-5 priority recommendations
- Be specific and actionable — avoid vague statements like "improve marketing"
- Recommendations must be ranked by potential business impact (rank 1 = highest impact)
- Extract real URLs from the research data for the sources field
"""


def strip_json_fences(text: str) -> str:
    """Remove markdown code fences if Claude accidentally includes them."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def build_research_summary(research: dict) -> str:
    """Condense the raw research into a prompt-friendly summary."""
    lines = [
        f"Business: {research['business_name']}",
        f"Description: {research['business_description']}",
        f"Category: {research['category']}",
        f"Known competitors: {', '.join(research['known_competitors']) or 'none provided'}",
        "",
        "=== DISCOVERY SEARCH RESULTS ===",
    ]
    for r in research.get("discovery_results", []):
        lines.append(f"[{r.get('url', '')}] {r.get('title', '')}: {r.get('content', '')[:400]}")

    lines.append("\n=== MARKET TREND RESULTS ===")
    for r in research.get("trend_results", []):
        lines.append(f"[{r.get('url', '')}] {r.get('title', '')}: {r.get('content', '')[:400]}")

    for competitor, results in research.get("deep_dive_results", {}).items():
        lines.append(f"\n=== {competitor.upper()} DEEP DIVE ===")
        for r in results:
            lines.append(f"[{r.get('url', '')}] {r.get('title', '')}: {r.get('content', '')[:400]}")

    return "\n".join(lines)


def analyze(research_file: str, business_name: str, business_description: str, output_path: str):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("[error] ANTHROPIC_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    with open(research_file, "r", encoding="utf-8") as f:
        research = json.load(f)

    # Allow CLI overrides for business name/description
    if business_name:
        research["business_name"] = business_name
    if business_description:
        research["business_description"] = business_description

    research_summary = build_research_summary(research)
    client = anthropic.Anthropic(api_key=api_key)

    def call_claude(extra_instruction: str = "") -> str:
        user_content = (
            f"Analyze the following competitive research and return the structured JSON report.\n"
            f"{extra_instruction}\n\n"
            f"{research_summary}"
        )
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )
        return message.content[0].text

    print("[info] Calling Claude for competitive gap analysis...")
    raw = call_claude()
    cleaned = strip_json_fences(raw)

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError:
        print("[warn] Claude returned invalid JSON — retrying with explicit instruction...")
        raw = call_claude("IMPORTANT: Your entire response must be valid JSON only. Do not include any text outside the JSON object.")
        cleaned = strip_json_fences(raw)
        try:
            result = json.loads(cleaned)
        except json.JSONDecodeError:
            raw_path = output_path.replace(".json", "_raw.txt")
            with open(raw_path, "w", encoding="utf-8") as f:
                f.write(cleaned)
            print(f"[error] Could not parse JSON after retry. Raw response saved to {raw_path}", file=sys.stderr)
            sys.exit(1)

    # Ensure required top-level fields are present
    required = {"business_name", "analysis_date", "executive_summary", "competitors",
                "market_patterns", "gaps_and_opportunities", "priority_recommendations"}
    missing = required - set(result.keys())
    if missing:
        print(f"[warn] Analysis JSON is missing fields: {missing}. Proceeding anyway.")

    result.setdefault("analysis_date", str(date.today()))
    result.setdefault("sources", [])

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"[ok] Analysis saved to {output_path}")
    print(f"     Competitors: {len(result.get('competitors', []))}")
    print(f"     Opportunities: {len(result.get('gaps_and_opportunities', []))}")
    print(f"     Recommendations: {len(result.get('priority_recommendations', []))}")


def main():
    parser = argparse.ArgumentParser(description="Analyze competitive research with Claude")
    parser.add_argument("--research-file", default=".tmp/competitor_raw.json")
    parser.add_argument("--business-name", default="")
    parser.add_argument("--business-description", default="")
    parser.add_argument("--output", default=".tmp/analysis.json")
    args = parser.parse_args()

    if not os.path.isfile(args.research_file):
        print(f"[error] Research file not found: {args.research_file}", file=sys.stderr)
        sys.exit(1)

    analyze(args.research_file, args.business_name, args.business_description, args.output)


if __name__ == "__main__":
    main()
