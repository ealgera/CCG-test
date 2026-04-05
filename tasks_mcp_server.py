from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from mcp.server.fastmcp import FastMCP

SCOPES = ["https://www.googleapis.com/auth/tasks"]
CREDENTIALS_FILE = Path(__file__).parent / "credentials.json"
TOKEN_FILE = Path(__file__).parent / "token.json"


def get_service():
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return build("tasks", "v1", credentials=creds)


mcp = FastMCP("Google Tasks")
_service = None


def service():
    global _service
    if _service is None:
        _service = get_service()
    return _service


@mcp.tool()
def list_tasks(tasklist_id: str = "@default") -> list[dict]:
    """Haal de lijst van openstaande taken op uit Google Tasks."""
    result = service().tasks().list(tasklist=tasklist_id, showCompleted=False, maxResults=50).execute()
    items = result.get("items", [])
    return [
        {
            "id": t["id"],
            "title": t.get("title", ""),
            "notes": t.get("notes", ""),
            "due": t.get("due", ""),
            "status": t.get("status", ""),
        }
        for t in items
    ]


@mcp.tool()
def create_task(title: str, notes: str = "", due: str = "", tasklist_id: str = "@default") -> dict:
    """Maak een nieuwe taak aan in Google Tasks. due-formaat: RFC 3339, bijv. '2026-04-10T00:00:00Z'."""
    body: dict = {"title": title}
    if notes:
        body["notes"] = notes
    if due:
        body["due"] = due
    result = service().tasks().insert(tasklist=tasklist_id, body=body).execute()
    return {"id": result["id"], "title": result.get("title", ""), "status": result.get("status", "")}


@mcp.tool()
def complete_task(task_id: str, tasklist_id: str = "@default") -> dict:
    """Markeer een taak als afgerond in Google Tasks."""
    result = service().tasks().update(
        tasklist=tasklist_id, task=task_id, body={"id": task_id, "status": "completed"}
    ).execute()
    return {"id": result["id"], "title": result.get("title", ""), "status": result.get("status", "")}


@mcp.tool()
def update_task(task_id: str, title: str = "", notes: str = "", due: str = "", tasklist_id: str = "@default") -> dict:
    """Pas de titel, notitie of deadline van een bestaande taak aan. due-formaat: RFC 3339."""
    body: dict = {"id": task_id}
    if title:
        body["title"] = title
    if notes:
        body["notes"] = notes
    if due:
        body["due"] = due
    result = service().tasks().patch(tasklist=tasklist_id, task=task_id, body=body).execute()
    return {"id": result["id"], "title": result.get("title", ""), "status": result.get("status", "")}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
