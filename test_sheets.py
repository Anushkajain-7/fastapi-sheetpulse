import os
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

load_dotenv()

SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
CREDS_PATH = os.getenv("GOOGLE_SHEETS_SA_JSON_PATH")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

creds = Credentials.from_service_account_file(CREDS_PATH, scopes=SCOPES)
service = build("sheets", "v4", credentials=creds)

# Read first 5 rows from the first sheet/tab
resp = service.spreadsheets().values().get(
    spreadsheetId=SHEET_ID,
    range="A1:E5"
).execute()

print("Connected. Sample read:")
print(resp.get("values", []))

# Write a simple marker into a tab named IngestionLog (creates values if tab exists)
service.spreadsheets().values().append(
    spreadsheetId=SHEET_ID,
    range="IngestionLog!A:D",
    valueInputOption="RAW",
    insertDataOption="INSERT_ROWS",
    body={"values": [["TEST_RUN", "OK", "Hello from FastAPI project", ""]]}
).execute()

print("Wrote a test row into IngestionLog (if tab exists).")
