import os
import requests
from typing import TypedDict, List, Any
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from pymilvus import MilvusClient
from github_auth import get_installation_access_token

load_dotenv()

class AgentState(TypedDict):
    event_type: str 
    repo_full_name: str
    installation_id: int
    issue_number: int
    issue_text: str
    category: str
    context: str
    final_response: str
    pr_number: int
    diff_url: str
    head_sha: str
    diff_text: str
    review_json: List[dict]

llm_flash = ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0)
llm_pro = ChatGoogleGenerativeAI(model="gemini-2.5-pro", temperature=0.2)


def classify_issue(state: AgentState):
    """Decides if the issue is a specific Question, a Bug report, or general chatter."""
    print(f"Classifying issue #{state['issue_number']}...")
    prompt = PromptTemplate.from_template(
        """You are a GitHub Maintainer Bot. Classify the following issue content:
        - "question": User asks how to do something.
        - "bug": User reports an error.
        - "other": Feature requests, spam, praise.
        
        Return ONLY the category name in lowercase.
        Issue Content: {issue_text}"""
    )
    chain = prompt | llm_flash | StrOutputParser()
    category = chain.invoke({"issue_text": state["issue_text"]}).strip().lower()
    
    if "question" in category: category = "question"
    elif "bug" in category: category = "bug"
    else: category = "other"
    return {"category": category}

def retrieve_docs(state: AgentState):
    """Searches Milvus for relevant documentation."""
    print("Searching knowledge base...")
    embeddings = GoogleGenerativeAIEmbeddings(model="models/text-embedding-004")
    client = MilvusClient(uri=os.getenv("MILVUS_URI"), token=os.getenv("MILVUS_TOKEN"))
    if "repo_docs" not in client.list_collections():
        return {"context": "No documentation found."}

    results = client.search(
        collection_name="repo_docs",
        data=[embeddings.embed_query(state["issue_text"])],
        limit=3,
        output_fields=["text"]
    )
    context_text = "\n\n".join([res['entity']['text'] for res in results[0]]) if results else ""
    return {"context": context_text}

def write_issue_response(state: AgentState):
    """Drafts a polite answer for issues."""
    print("Writing issue response...")
    if state["category"] == "question":
        template = """You are a Developer Advocate. Answer the user using this context:
        {context}
        User Question: {issue_text}"""
    elif state["category"] == "bug":
        template = """You are a QA Engineer. Thank the user for the bug report. 
        Ask for reproduction steps if missing. Issue: {issue_text}"""
    else:
        return {"final_response": "Thanks for opening this issue! A maintainer will look shortly."}

    chain = PromptTemplate.from_template(template) | llm_pro | StrOutputParser()
    response = chain.invoke({"context": state.get("context", ""), "issue_text": state["issue_text"]})
    return {"final_response": response}

def post_issue_comment(state: AgentState):
    """Posts a simple comment on an Issue."""
    print("Posting issue comment...")
    token = get_installation_access_token(state["installation_id"])
    url = f"https://api.github.com/repos/{state['repo_full_name']}/issues/{state['issue_number']}/comments"
    requests.post(url, json={"body": state["final_response"]}, headers={
        "Authorization": f"Token {token}", "Accept": "application/vnd.github.v3+json"
    })
    return {}

def fetch_diff(state: AgentState):
    """Fetches the raw diff of the Pull Request."""
    print(f"Fetching Diff for PR #{state['pr_number']}...")
    token = get_installation_access_token(state["installation_id"])

    url = f"https://api.github.com/repos/{state['repo_full_name']}/pulls/{state['pr_number']}"
    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/vnd.github.v3.diff"
    }
    resp = requests.get(url, headers=headers)
    
    if resp.status_code == 200:
        diff_text = resp.text[:500000] 
        return {"diff_text": diff_text}
    else:
        print(f"Error fetching diff: {resp.status_code}")
        return {"diff_text": ""}

def analyze_code(state: AgentState):
    """Finds bugs in the diff."""
    print("Analyzing code diff...")
    if not state["diff_text"]:
        return {"review_json": []}

    prompt = PromptTemplate.from_template(
        """You are a Senior Software Engineer doing a Code Review.
        Analyze the git diff below. Identify bugs, security vulnerabilities, or major inefficiencies.
        Do NOT comment on minor formatting or style unless it breaks code.
        
        Output a JSON LIST of objects. Each object must have:
        - "path": The file path (e.g., "src/main.py")
        - "line": The line number in the NEW file where the issue is.
        - "body": A concise, constructive comment about the issue.
        
        If the code looks good, return an empty list [].
        
        Diff:
        {diff_text}
        """
    )
    chain = prompt | llm_pro | JsonOutputParser()
    
    try:
        review_data = chain.invoke({"diff_text": state["diff_text"]})
        if isinstance(review_data, list):
            return {"review_json": review_data}
    except Exception as e:
        print(f"Parsing error: {e}")
    
    return {"review_json": []}

def post_pr_review(state: AgentState):
    """Submits the review to GitHub."""
    print("Submitting PR Review...")
    token = get_installation_access_token(state["installation_id"])
    url = f"https://api.github.com/repos/{state['repo_full_name']}/pulls/{state['pr_number']}/reviews"
    
    comments = []
    for item in state["review_json"]:
        comments.append({
            "path": item.get("path"),
            "line": int(item.get("line")),
            "side": "RIGHT",
            "body": item.get("body")
        })

    if not comments:
        body_text = "Looks good!"
        event = "COMMENT"
    else:
        body_text = "I found a few things to check."
        event = "COMMENT"

    payload = {
        "commit_id": state["head_sha"],
        "body": body_text,
        "event": event,
        "comments": comments
    }

    resp = requests.post(url, json=payload, headers={
        "Authorization": f"Token {token}", 
        "Accept": "application/vnd.github.v3+json"
    })
    
    if resp.status_code == 200:
        print("Review posted!")
    else:
        print(f"Failed to post review: {resp.text}")
    return {}

workflow = StateGraph(AgentState)

workflow.add_node("classify", classify_issue)
workflow.add_node("retrieve", retrieve_docs)
workflow.add_node("write_issue", write_issue_response)
workflow.add_node("post_issue", post_issue_comment)

workflow.add_node("fetch_diff", fetch_diff)
workflow.add_node("analyze_code", analyze_code)
workflow.add_node("post_review", post_pr_review)

def route_event(state):
    if state["event_type"] == "pr":
        return "fetch_diff"
    return "classify"

workflow.set_conditional_entry_point(
    route_event,
    {
        "fetch_diff": "fetch_diff",
        "classify": "classify"
    }
)

workflow.add_conditional_edges(
    "classify",
    lambda x: "retrieve" if x["category"] == "question" else "write_issue",
    {"retrieve": "retrieve", "write_issue": "write_issue"}
)
workflow.add_edge("retrieve", "write_issue")
workflow.add_edge("write_issue", "post_issue")
workflow.add_edge("post_issue", END)

workflow.add_edge("fetch_diff", "analyze_code")
workflow.add_edge("analyze_code", "post_review")
workflow.add_edge("post_review", END)

app_agent = workflow.compile()