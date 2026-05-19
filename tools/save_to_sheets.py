"""
Append a summary row to Google Sheets for longitudinal competitive tracking.

Usage:
  python tools/save_to_sheets.py \
    --analysis-file .tmp/analysis.json \
    --pdf-filename competitive_report_2025-05-18.pdf

Requires:
  - GOOGLE_SHEETS_ID in .env
  - credentials.json (OAuth Desktop App) in project root
  - On first run: opens browser to authorize; creates token.json
"""

import argparse
import json
import os
import sys
from datetime import date

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEET_NAME = "Competitive Analysis Log"
HEADERS = [
    "Run Date", "Business Name", "Competitors Found",
    "Top Opportunity 1", "Top Opportunity 2", "Top Opportunity 3",
    "PDF Filename", "Recommendations Count",
]


def get_credentials() -> Credentials:
    creds = None
    if os.path.isfile("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.isfile("credentials.json"):
                print("[error] credentials.json not found. Download it from Google Cloud Console.", file=sys.stderr)
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return creds


def ensure_headers(service, sheet_id: str):
    """Write header row if the sheet is empty."""
    result = service.spreadsheets().values().get(
        spreadsheetId=sheet_id,
        range=f"{SHEET_NAME}!A1:H1",
    ).execute()
    if not result.get("values"):
        service.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range=f"{SHEET_NAME}!A1",
            valueInputOption="RAW",
            body={"values": [HEADERS]},
        ).execute()


def append_row(analysis_file: str, pdf_filename: str):
    sheet_id = os.environ.get("GOOGLE_SHEETS_ID")
    if not sheet_id:
        print("[error] GOOGLE_SHEETS_ID not set in .env", file=sys.stderr)
        sys.exit(1)

    with open(analysis_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    competitors = [c.get("name", "") for c in data.get("competitors", [])]
    opportunities = data.get("gaps_and_opportunities", [])

    row = [
        data.get("analysis_date", str(date.today())),
        data.get("business_name", ""),
        ", ".join(competitors),
        opportunities[0][:120] if len(opportunities) > 0 else "",
        opportunities[1][:120] if len(opportunities) > 1 else "",
        opportunities[2][:120] if len(opportunities) > 2 else "",
        pdf_filename,
        len(data.get("priority_recommendations", [])),
    ]

    creds = get_credentials()
    service = build("sheets", "v4", credentials=creds)

    # Create the named sheet tab if it doesn't exist
    spreadsheet = service.spreadsheets().get(spreadsheetId=sheet_id).execute()
    existing_sheets = [s["properties"]["title"] for s in spreadsheet.get("sheets", [])]
    if SHEET_NAME not in existing_sheets:
        service.spreadsheets().batchUpdate(
            spreadsheetId=sheet_id,
            body={"requests": [{"addSheet": {"properties": {"title": SHEET_NAME}}}]},
        ).execute()
        print(f"[info] Created sheet tab '{SHEET_NAME}'")

    ensure_headers(service, sheet_id)

    service.spreadsheets().values().append(
        spreadsheetId=sheet_id,
        range=f"{SHEET_NAME}!A1",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [row]},
    ).execute()

    print(f"[ok] Row appended to Google Sheet ({sheet_id})")
    print(f"     Business: {data.get('business_name')} | Date: {row[0]} | Competitors: {len(competitors)}")


def main():
    parser = argparse.ArgumentParser(description="Append analysis run to Google Sheets tracking log")
    parser.add_argument("--analysis-file", default=".tmp/analysis.json")
    parser.add_argument("--pdf-filename", default="")
    args = parser.parse_args()

    if not os.path.isfile(args.analysis_file):
        print(f"[error] Analysis file not found: {args.analysis_file}", file=sys.stderr)
        sys.exit(1)

    append_row(args.analysis_file, args.pdf_filename)


if __name__ == "__main__":
    main()
