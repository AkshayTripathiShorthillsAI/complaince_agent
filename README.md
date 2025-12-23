# Pharmaceutical Compliance Agent (CCO)

AI Chief Compliance Officer agent using AWS Bedrock (Claude) with specialized skills and Google Drive MCP integration.

## 🎯 What This Agent Does

This agent helps with pharmaceutical SOP (Standard Operating Procedure) compliance:

- **Answers questions** about procedures ("How do I calibrate the balance?")
- **Verifies compliance** ("We logged temps every 3 hours. Is that compliant?")
- **Drafts and sends emails** with audit findings or compliance reports
- **Autonomously decides** which skills to use based on your query (Parse → Triage → Execute)

## 🏗️ Architecture

```
User Query
    ↓
CCO Agent (Think → Act Model)
    ↓
Parse → Triage → Execute
    ↓
2 Main Skills:
    1. Compliance Auditor & Standard Adherence
       ├── auditor-skills.md (Gap Analysis)
       └── sme-skills.md (Instructional)
    2. Email Communication Assistant
    ↓
Google Drive MCP (SOP Retrieval)
    ↓
Answer
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure AWS Credentials

Create a `.env` file:

```bash
# AWS Bedrock Configuration
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGION=us-east-1

# Bedrock Model ID (your inference profile ARN)
BEDROCK_MODEL_ID=arn:aws:bedrock:us-east-1:805540377185:inference-profile/us.anthropic.claude-sonnet-4-5-20250929-v1:0

# SOP Library (Local files)
# Ensure sop_library.csv exists for metadata
```

### 3. Configure Google Drive MCP

Place OAuth credentials in `config/` directory:

- `gcp-oauth.keys.json` - Client ID and Secret
- `.gdrive-server-credentials.json` - Access/Refresh tokens

### 4. Run the Agent

**Interactive Mode:**

```bash
python main.py --interactive
```

**Single Query:**

```bash
python main.py "How do I calibrate the analytical balance?"
```

**Examples:**

```bash
python main.py
```

## 📁 Project Structure

```
complaince_agent/
├── main.py                 # Entry point - START HERE
├── cco_agent/
│   ├── agent.py           # Main agent (uses AWS Bedrock)
│   └── __init__.py
├── skills/                 # Skills (Think-then-Act Pattern)
│   ├── compliance_auditor_and_standard_adherence/
│   │   ├── SKILL.md       # Main compliance skill
│   │   ├── auditor-skills.md  # Gap analysis workflow
│   │   └── sme-skills.md      # Instructional workflow
│   └── email_communication_assistant/
│       └── SKILL.md       # Email drafting/sending
├── config/                 # Google Drive OAuth credentials
├── data/                   # Downloaded SOP files
├── sop_library.csv        # SOP metadata index
├── requirements.txt
└── README.md              # This file
```

## 🎓 The 2 Main Skills

### 1. Compliance Auditor and Standard Adherence

**Primary skill for all compliance tasks.** Routes to sub-skills:

#### Sub-Skill A: Auditor Skills (auditor-skills.md)

- **When:** User describes a real-world scenario and asks to verify compliance
- **Workflow:**
  1. Deconstruct and Clarify (normalize terminology, decompose into claims)
  2. Triage Claims (map to SOPs, version validation, scope confirmation)
  3. Execute Audit (gap analysis, risk classification, verdict)

#### Sub-Skill B: SME Skills (sme-skills.md)

- **When:** User asks "How-to" questions, seeks definitions, or procedures
- **Workflow:**
  1. Analyze and Structure (normalize, extract entities)
  2. Triage Request (map to SOP, confirm document scope)
  3. Extract and Deliver (safety scan, content transformation)

### 2. Email Communication Assistant

**For all communication tasks:**

- Draft compliance emails
- Summarize incoming emails
- Send audit findings to recipients
- Compose deviation reports

## 🔧 Special Features

### Google Drive MCP Integration (SOP Retrieval)

**SOPs are fetched dynamically from Google Drive** using MCP tools:

- **Credentials:** OAuth2 authentication stored in `config/` directory
- **Caching:** Downloaded files stored in `data/` directory
- **Docker Execution:** Node.js scripts run in Docker containers for isolation

**Retrieval Process:**

1. Check cache first (`ls data/*.pdf`)
2. If not cached, use Node.js + googleapis to download from Google Drive
3. Extract PDF text using Python (PyMuPDF/fitz)
4. Proceed with analysis using extracted content

### SOP Library Metadata

- **Master Index:** `sop_library.csv` - Contains Domain, SOP Number, Version, Description
- Search by keywords
- Filter by domain
- Version validation

### Code Execution

The agent can write and execute Python code on the fly to:

- Parse `sop_library.csv` using pandas
- Filter SOPs by domain, keywords, or version
- Process SOP metadata
- Perform advanced searches and transformations

**Example:** Claude writes code like this automatically:

```python
import pandas as pd

# Read SOP library CSV
sop_df = pd.read_csv('sop_library.csv')

# Filter by domain
qc_sops = sop_df[sop_df['Domain'] == 'Quality Control']

# Search by keywords
keyword = "balance calibration"
matching = sop_df[sop_df['SOP Description / Scope'].str.contains(keyword, case=False)]
```

## 📝 Example Queries

**Instructional:**

- "How do I calibrate the analytical balance?"
- "What are the requirements for batch release?"

**Audit:**

- "We logged temperatures every 3 hours instead of every 2. Is that compliant?"
- "I calibrated the balance after use. Was that correct?"

## 🐛 Troubleshooting

**"AWS credentials not found"**

- Set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in `.env`
- OR use `AWS_PROFILE=your_profile`

**"Model ID not found"**

- Verify your `BEDROCK_MODEL_ID` is correct
- Check inference profile exists in your AWS account

**"SOP library not found"**

- Ensure `sop_library.csv` exists in project root
- Ensure `13. List of all the SOPs/` directory exists with PDF files
- Check file paths in error messages

## 📚 How It Works

1. **You ask a question** → Agent receives query
2. **Agent analyzes** → Decides which skills to use
3. **Skills execute** → Process query using SOP library
4. **Triage skill** → Can write code to process local SOP library
5. **Agent responds** → Provides comprehensive answer

## 🔗 Key Files

- `main.py` - Run this to start the agent
- `cco_agent/agent.py` - Main agent implementation
- `skills/*/SKILL.md` - Skill definitions (read by agent)
- SOPs are accessed from local CSV index and PDF files

## 💡 Tips

- Be specific in queries for better results
- The agent autonomously decides workflow
- Triage skill can use code execution for complex tasks
- Local SOP library (CSV + PDF files) required

## 📝 Logging

All agent activity is logged to `logs/agent.log`:

- Step-by-step processing
- Token usage (input/output per iteration)
- Tool calls and results
- Errors with full tracebacks

See `LOGGING.md` for details.

---

**Ready to use!** Run `python main.py --interactive` to get started. 🏥✅
