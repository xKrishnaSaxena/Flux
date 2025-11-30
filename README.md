# Flux: AI Maintainer Agent

Flux is an open-source, autonomous AI agent designed to streamline GitHub repository maintenance. Built on a graph-based architecture, it functions similarly to commercial tools like CodeRabbit or Dosu — but is fully customizable, self-hosted, and free.

Flux connects to your repository via GitHub Webhooks to intelligently triage issues and review pull requests in real-time.

## Features

### 1. Intelligent Issue Triage

Flux listens for new issues and classifies them immediately:

- **Questions:** Uses RAG (Retrieval-Augmented Generation) to search your project documentation and draft accurate, context-aware answers.
- **Bug Reports:** Acts as a QA engineer , acknowledges the report and requests reproduction steps if missing.
- **General Chatter:** Responds politely and helpfully to off-topic or casual comments.

### 2. Automated Code Review

Flux monitors Pull Requests and provides detailed, line-by-line feedback:

- **Diff Analysis:** Fetches raw git diffs for opened or synchronized PRs.
- **Senior Engineer Persona:** Powered by Google Gemini 2.5 Pro to detect logic bugs, security vulnerabilities, performance issues, and style inconsistencies.
- **Inline Comments:** Posts precise review comments directly on specific lines in the PR just like a human senior developer.

## Tech Stack

- **Orchestration:** LangGraph (stateful, multi-agent workflows)
- **LLMs:**
  - Google Gemini 2.0 Flash (fast triage & classification)
  - Gemini 2.5 Pro (deep code analysis & reasoning)
- **Vector Database:** Milvus (document embeddings & retrieval)
- **Backend:** FastAPI + Uvicorn
- **Authentication:** GitHub Apps (JWT + Installation Access Tokens)

## Architecture

Flux uses a stateful LangGraph workflow to handle GitHub events:

```mermaid
graph TD
    Start([Webhook Event]) --> Router{Event Type?}
    Router -->|Issue| Classify[Classify Issue]
    Router -->|Pull Request| FetchDiff[Fetch Git Diff]

    Classify -->|Question| Retrieve[Retrieve Docs from Milvus]
    Classify -->|Bug / Other| WriteResp[Draft Response]

    Retrieve --> WriteResp
    WriteResp --> PostComment[Post GitHub Comment]

    FetchDiff --> Analyze[Analyze Code with Gemini Pro]
    Analyze --> PostReview[Submit PR Review]
```

## Setup & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/Flux.git
cd Flux
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the root directory:

```env
# GitHub App Configuration
GITHUB_APP_ID=123456
GITHUB_WEBHOOK_SECRET=your_webhook_secret
GITHUB_PRIVATE_KEY_PATH=flux-private-key.pem

# Google AI Studio
GOOGLE_API_KEY=your_google_api_key

# Milvus Vector DB (Zilliz Cloud or self-hosted)
MILVUS_URI=https://in03-....api.gcp-us-west1.zillizcloud.com
MILVUS_TOKEN=your_milvus_token
```

### 4. Set Up GitHub App

1. Go to [GitHub Developer Settings](https://github.com/settings/apps) → **New GitHub App**
2. Fill in:
   - App name: `Flux Agent`
   - Homepage URL: your repo or website
   - Webhook URL: `https://your-domain.com/webhook` (use ngrok for local testing)
3. Permissions:
   - Issues: **Read & write**
   - Pull requests: **Read & write**
   - Repository contents: **Read-only**
4. Events to subscribe:
   - Issues
   - Issue comments
   - Pull requests
   - Pull request reviews
5. Generate and download the **Private Key** (`.pem`) → save as `flux-private-key.pem` in project root

## Usage

### Step 1: Ingest Documentation

Teach Flux about your project:

```bash
python ingest_script.py
```

> This clones your repo, processes Markdown/docs files, generates embeddings, and stores them in Milvus.

Update `REPO_URL` in `ingest_script.py` before running.

### Step 2: Run the Agent

```bash
uvicorn main:app --reload
```

### Step 3: Expose Locally (Optional)

For local development, use ngrok:

```bash
ngrok http 8000
```

Then update your GitHub App webhook URL to the ngrok forwarding address (e.g., `https://abc123.ngrok.app/webhook`)

## Project Structure

```
.
├── main.py              # FastAPI entrypoint & webhook handler
├── agent.py             # LangGraph state machine & agent logic
├── github_auth.py       # GitHub App authentication
├── ingest_script.py     # Documentation ingestion pipeline
├── requirements.txt
├── .env                 # (gitignored) credentials
└── flux-private-key.pem # GitHub App private key
```
