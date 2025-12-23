---
name: compliance-auditor-and-standard-adherence
description: Reviews user queries to rigorously evaluate user-reported actions against adherence to internal SOPs and provides operational guidance, definitions, or process explanations contained within the SOPs. Use this skill when a user seeks clarification on standard operating procedures or when their actions need to be audited against these standards.
---

# Compliance Auditor and Standard Adherence Skill

## Purpose

This is your primary skill for all compliance-related tasks. It rigorously evaluates user-reported actions against internal SOPs, performs audits, and provides authoritative guidance, definitions, or process explanations contained within the SOPs.

## When to Use

Invoke this skill when the user's query involves:

- **Auditing a process** or verifying if an action complies with established standards → Refer to `auditor-skills.md`
- **Asking for clarification on an SOP**, seeking a definition, or requiring an explanation of procedures → Refer to `sme-skills.md`

## Sub-Skill Routing

Based on the user's intent, you must route to the appropriate sub-skill:

### For Audit/Verification Queries:

When the user describes a real-world operational scenario (e.g., a deviation, a manufacturing step, a corrective action or any action taken) and asks to verify compliance, follow the workflow in **auditor-skills.md**.

### For Instructional/Explanatory Queries:

When a user's query is a request for clarification, definitions, or procedures contained within the official SOP documents, follow the workflow in **sme-skills.md**.

## Environment & Resources

- **Docker:** Access to Docker daemon to run ephemeral containers
- **Google Drive Credentials:** OAuth credentials mounted at `/config/`
  - `/config/gcp-oauth.keys.json` - Client ID and Secret
  - `/config/.gdrive-server-credentials.json` - Access/Refresh tokens
- **Data Directory:** Downloaded files saved to `/data/` (mounted volume)
- **Tools Available:** `run_command`, `execute_python_code`

## SOP Document Library Access

The SOP document library metadata is stored in `sop_library.csv` with columns:

- Domain
- Section / Sub-Domain
- SOP Number
- Version
- SOP Description / Scope

**ALWAYS** use `execute_python_code` to read and search the library using pandas.

## Cross-Reference Files

This skill references two detailed workflow files:

1. **auditor-skills.md** - For compliance verification and gap analysis
2. **sme-skills.md** - For instructional synthesis and procedural extraction
