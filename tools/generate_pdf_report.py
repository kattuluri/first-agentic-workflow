"""
Generate a branded competitive intelligence PDF report.

Usage:
  python tools/generate_pdf_report.py \
    --analysis-file .tmp/analysis.json \
    --brand-config brand_config.json \
    --output .tmp/competitive_report_2025-05-18.pdf
"""

import argparse
import base64
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

load_dotenv()


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def logo_as_data_uri(logo_path: str) -> tuple[bool, str]:
    """Return (exists, data_uri). Embeds the logo so the HTML is fully self-contained."""
    if not os.path.isfile(logo_path):
        return False, ""
    ext = Path(logo_path).suffix.lower()
    mime = {".png": "image/png", ".svg": "image/svg+xml",
            ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(ext, "image/png")
    with open(logo_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return True, f"data:{mime};base64,{b64}"


def render_pdf(analysis_file: str, brand_config_file: str, output_path: str):
    data = load_json(analysis_file)
    brand = load_json(brand_config_file)

    logo_exists, logo_data_uri = logo_as_data_uri(brand.get("logo_path", ""))
    if not logo_exists:
        print(f"[warn] Logo not found at '{brand.get('logo_path')}' — generating without logo.")

    template_dir = Path(__file__).parent.parent / "templates"
    env = Environment(loader=FileSystemLoader(str(template_dir)))
    template = env.get_template("report_template.html")

    html_content = template.render(
        brand=brand,
        data=data,
        logo_exists=logo_exists,
        logo_data_uri=logo_data_uri,
    )

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # Write HTML to a temp file so Playwright can load it as file:// URL
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", encoding="utf-8", delete=False) as tmp:
        tmp.write(html_content)
        tmp_path = tmp.name

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"file:///{tmp_path.replace(os.sep, '/')}")
            # Wait for Google Fonts to load
            page.wait_for_load_state("networkidle", timeout=15000)
            page.pdf(
                path=output_path,
                format="A4",
                print_background=True,
                margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            )
            browser.close()
    finally:
        os.unlink(tmp_path)

    size_kb = os.path.getsize(output_path) / 1024
    if size_kb < 10:
        print(f"[warn] Output PDF is only {size_kb:.1f} KB — possible rendering issue.")
    else:
        print(f"[ok] PDF written to {output_path} ({size_kb:.0f} KB)")


def main():
    parser = argparse.ArgumentParser(description="Generate branded competitive intelligence PDF")
    parser.add_argument("--analysis-file", default=".tmp/analysis.json")
    parser.add_argument("--brand-config", default="brand_config.json")
    parser.add_argument("--output", default=f".tmp/competitive_report_{date.today()}.pdf")
    args = parser.parse_args()

    if not os.path.isfile(args.analysis_file):
        print(f"[error] Analysis file not found: {args.analysis_file}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(args.brand_config):
        print(f"[error] Brand config not found: {args.brand_config}", file=sys.stderr)
        sys.exit(1)

    render_pdf(args.analysis_file, args.brand_config, args.output)


if __name__ == "__main__":
    main()
