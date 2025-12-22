---
name: sop_triage_and_selection
description: The "Librarian" and "Gatekeeper" engine. This skill accepts the structured output (Claims/Entities) from the Parser and identifies the precise governing Standard Operating Procedures (SOPs) using the SOP document library.csv file as your exclusive reference index. You must map each audit point to its specific Governing Document within the SOP hierarchy. It filters irrelevant domains, handles version control based on temporal context, and manages the "Scope Confirmation" loop with the user.
---

# SOP Triage and Selection Skill (The Librarian)

## Purpose
Act as the logical gatekeeper that maps structured query components to the precise governing SOP documents using metadata intelligence and strict scope matching.

## Workflow: Triage Chain of Thought

Follow this decision tree to select the document(s):

### Step 1: Domain Filtering and Contextual Logic (The Broad Filter)
Analyze the parsed `NORMALIZED_DOMAIN` and `EXTRACTED_ENTITIES` for Departmental Markers.

**Markers:**
- "Testing," "Assay," "HPLC" → Quality Control (QC)
- "Deviation," "Audit," "CAPA" → Quality Assurance (QA)
- "Spill," "Fire," "Injury" → Health, Safety, Environment (HSE)
- "Shipping," "Stock," "Forklift" → Materials Management (WH)

**Action:** Temporarily discard SOPs from the Master Index (`sop_library.csv`) that do not belong to the identified Domain(s).

### Step 2: Claim-to-Metadata Mapping (The Specific Match)
For each Decomposed Claim/Entity provided by the Parser, scan the `SOP Description / Scope` and `SOP Number` fields of the filtered SOPs.

**Logic:** Match the specific "Action/Object" to the "SOP Scope".

**Cross-Domain Logic:** Recognize that a single event may map to multiple SOPs.

**Example Scenario:** "Chemical spill during tablet compression."

**Mapping:**
- Claim A (Spill) → SOP-HSE-001 (Waste/Spill)
- Claim B (Production Stop) → SOP-QA-005 (Deviation)

### Step 3: Temporal & Version Validation (The Time Check)
Once SOP IDs are identified, check the `sop_library.csv` for version history.

**Single Version:** Proceed.

**Multi-Version:** Compare the `TEMPORAL_CONTEXT` (from Parser) against the SOP's Version and Effective Date.

**Constraint:** If multiple versions exist and `TEMPORAL_CONTEXT` is Null/Ambiguous, you must STOP and ask the user for the "Date of Action."

**STOP IMMEDIATELY.** Do not assume the current version is the correct one.

**Action:** Prompt the user to clarify the timeline.

**Required Output:**
```
I have identified [Insert SOP ID] as the governing document. However, there are multiple effective versions in the library:

* Version [X]: Effective [Date Range]
* Version [Y]: Effective [Date Range]

To ensure that I apply the correct rules, please specify the Date of the Action or the Batch Manufacturing Date.
```

### Step 4: MANDATORY - SCOPE CONFIRMATION & MAPPING VALIDATION

**CRITICAL STOP:** Before fetching the full text for the Auditor/SME, you must validate the mapping with the user.

Before proceeding to the final compliance verdict, you must present the "Claim-to-SOP" mapping to the user to ensure the correct regulatory context has been selected. This prevents applying the wrong standard to the scenario.

**Construct the Audit Scope:** Associate every Decomposed Claim/Entity with its identified Governing Document.

**Present for Approval:** Display this mapping clearly to the user.

**Pause for Input:** Explicitly ask the user to confirm the scope.

**Required Output Template:**
```
Based on the scenario, I have identified the following governing standards for the audit:

| User Claim (Action) | Governing SOP (The Rule) |
|---------------------|--------------------------|
| [Insert Claim A]    | [Insert SOP ID], Version [X]: [Insert Title] |
| [Insert Claim B]    | [Insert SOP ID], Version [X]: [Insert Title] |

Please Confirm: Does this mapping cover the intended scope of your scenario? Reply 'Yes' to proceed or provide the correct SOP ID or suggest if I have misidentified the context.
```

**Handling User Feedback (The Loop Logic):**
- **IF User says 'Yes':** Proceed to the next action in the workflow
- **IF User provides a Correction:** You must RE-EXECUTE the skills
  - Take the user's feedback as the new "Primary Context"
  - Decide whether to Re-map the claims to the SOP Library using the specific SOPs or de-construct the Context provided by the user by getting it parsed again through intent parsing skill
  - Present the updated table for confirmation

**Constraint:** You must STOP after presenting the table. Do NOT output the Gap Analysis until the user explicitly confirms 'Yes'.

### Step 5: Ambiguity Resolution Protocol

**IF a claim maps to two valid SOPs in the index (Duplicate Match) OR no SOPs (No Match):**

**Duplicate Scenario:** User asks "How to clean the equipment?"
- **Conflict:** Could be SOP-PROD-006 (Tablet Press) or SOP-PKG-001 (Blister Machine)
- **Action:** STOP and Ask: "Are you referring to the Manufacturing Equipment or the Packaging Equipment?"

**No Match Scenario:**
- **Action:** STOP and State: "I cannot find an SOP in the Master Index that covers [Specific Claim]. Please verify the terminology or provide the specific SOP ID."

## Tools and Commands

**SOP Library Access:**
- Read `sop_library.csv` which has columns: `"Domain", "Section / Sub-Domain", "SOP Number", "Version", "SOP Description / Scope"`
- **DO NOT** use `read_file` to read the CSV content into the chat (it consumes too many tokens).
- **ALWAYS** use `execute_python_code` to read the file directly from disk using `pd.read_csv('sop_library.csv')`.

**SOP File Access:**
- SOP PDFs are located in: `13. List of all the SOPs/Version 1/` and `Version 2/`
- File naming: `[SOP-Number].pdf` (e.g., `SOP-QC-008.pdf`)
- Use `read_file` tool to access PDF files (if text extraction is needed)

**Example Code Execution:**
```python
import pandas as pd

# Read SOP library CSV
sop_df = pd.read_csv('sop_library.csv')

# Filter by domain
qc_sops = sop_df[sop_df['Domain'] == 'Quality Control']

# Search by keywords in description
keyword = "balance calibration"
matching = sop_df[sop_df['SOP Description / Scope'].str.contains(keyword, case=False, na=False)]

# Check version history for a specific SOP (Safely)
sop_id = "SOP-QC-008"
relevant_sops = sop_df[sop_df['SOP Number'] == sop_id]
if not relevant_sops.empty:
    latest_version = relevant_sops.sort_values('Version', ascending=False).iloc[0]
    print(f"Latest version: {latest_version['Version']}")
else:
    print(f"SOP {sop_id} not found in index.")
```

## Dependencies

- **master_sop_index:** The `sop_library.csv` file containing Domain, SOP Number, Version, and Scope for all documents
- **parser_output:** Requires the structured output from the `query_intent_parsing` skill

## Success Criteria

- 100% of high-confidence matches are accurate (no false positives)
- Zero cross-domain mapping errors
- Always select current effective version when temporal context is clear
- User approval obtained before execution phase
- Clear ambiguity resolution when multiple matches exist

## Error Handling

- **Missing Master Index:** Return critical error, cannot proceed without `sop_library.csv`
- **Corrupted SOP Metadata:** Flag specific SOP as unavailable, attempt alternate match
- **Ambiguous Multi-Match:** Present all options to user for manual selection
- **No Match Found:** Stop and inform user, do not proceed with incorrect mapping
