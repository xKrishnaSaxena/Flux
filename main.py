import os
import hmac
import hashlib
import json
from fastapi import FastAPI, Request, HTTPException, Header, BackgroundTasks
from dotenv import load_dotenv

from agent import app_agent

load_dotenv()

app = FastAPI()
WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET")

def run_agent_task(payload: dict):
    """
    Extracts data from the webhook payload and runs the LangGraph agent.
    """
    action = payload.get("action")
    repo = payload.get("repository")
    installation = payload.get("installation")
    
    if "issue" in payload and action == "opened":
        issue = payload["issue"]
        print(f"Triggering Agent for Issue #{issue['number']}")
        
        initial_state = {
            "event_type": "issue",
            "issue_number": issue["number"],
            "issue_text": f"{issue['title']}\n\n{issue['body']}",
            "repo_full_name": repo["full_name"],
            "installation_id": installation["id"],
            "category": "", "context": "", "final_response": "", # Defaults
            "pr_number": 0, "diff_url": "", "head_sha": "", "diff_text": "", "review_json": [] # Empty PR fields
        }
        app_agent.invoke(initial_state)

    elif "pull_request" in payload and action in ["opened", "synchronize"]:
        pr = payload["pull_request"]
        print(f"Triggering Agent for PR #{pr['number']}")
        
        initial_state = {
            "event_type": "pr",
            "repo_full_name": repo["full_name"],
            "installation_id": installation["id"],
            "pr_number": pr["number"],
            "diff_url": pr["diff_url"],
            "head_sha": pr["head"]["sha"],
            "issue_number": 0, "issue_text": "", "category": "", "context": "", "final_response": "", 
            "diff_text": "", "review_json": []
        }
        app_agent.invoke(initial_state)

@app.post("/webhook")
async def webhook_handler(
    request: Request, 
    background_tasks: BackgroundTasks, 
    x_hub_signature_256: str = Header(None)
):
    payload_body = await request.body()
    if not x_hub_signature_256:
        raise HTTPException(status_code=403, detail="Signature missing")
    
    if WEBHOOK_SECRET:
        hash_algorithm, github_signature = x_hub_signature_256.split('=', 1)
        local_signature = hmac.new(
            key=WEBHOOK_SECRET.encode('utf-8'), 
            msg=payload_body, 
            digestmod=hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(local_signature, github_signature):
            raise HTTPException(status_code=403, detail="Invalid signature!")
    
    data = json.loads(payload_body)
    
    background_tasks.add_task(run_agent_task, data)
    
    return {"status": "accepted", "message": "Agent started in background"}