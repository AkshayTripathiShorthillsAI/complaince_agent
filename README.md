# Pharmaceutical Compliance Agent (CCO)

AI Chief Compliance Officer agent using AWS Bedrock (Claude) with 4 specialized skills.

## 🎯 What This Agent Does

This agent helps with pharmaceutical SOP (Standard Operating Procedure) compliance:
- **Answers questions** about procedures ("How do I calibrate the balance?")
- **Verifies compliance** ("We logged temps every 3 hours. Is that compliant?")
- **Autonomously decides** which skills to use based on your query

## 🏗️ Architecture

```
User Query
    ↓
CCO Agent (Brain)
    ↓
4 Skills (Tools):
    1. Query Parser → Understands your question
    2. Triage → Finds relevant SOPs (uses local CSV + code execution)
    3. Auditor → Checks compliance
    4. SME → Provides instructions
    ↓
SOP Library (Knowledge Base)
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
# Ensure sop_library.csv and SOP PDFs are in place
```

### 3. Run the Agent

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
final_project/
├── main.py                 # Entry point - START HERE
├── cco_agent/
│   ├── agent.py           # Main agent (uses AWS Bedrock)
│   └── __init__.py
├── skills/                 # 4 Skills (Anthropic Skills pattern)
│   ├── query_parser/SKILL.md
│   ├── triage/SKILL.md    # Can use code execution
│   ├── auditor/SKILL.md
│   └── sme/SKILL.md
├── requirements.txt
└── README.md             # This file
```

## 🎓 The 4 Skills

### 1. Query Parser
- Normalizes terminology ("temps" → "temperatures")
- Classifies intent (INSTRUCTIONAL vs AUDIT)
- Extracts entities/claims

### 2. Triage (The Librarian)
- Maps queries to relevant SOPs using `sop_library.csv`
- **Can write Python code** to process SOP data
- Searches local SOP PDF files in `13. List of all the SOPs/`
- Validates domain scope

### 3. Compliance Auditor
- Evaluates actions against SOP requirements
- Performs gap analysis
- Provides compliance verdicts

### 4. Subject Matter Expert
- Extracts instructional content from SOPs
- Provides step-by-step procedures
- Prioritizes safety warnings

## 🔧 Special Features

### Local SOP Library (SOP Storage)
**All SOPs are stored locally** - CSV index + PDF files!

- **Master Index:** `sop_library.csv` - Contains Domain, SOP Number, Version, Description
- **SOP PDFs:** `13. List of all the SOPs/Version [1|2]/[SOP-Number].pdf`
- Browse SOPs by domain
- Search by keywords in CSV
- Read SOP PDF files directly

### Code Execution (Triage Skill)
The Triage skill can write and execute Python code on the fly to:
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
