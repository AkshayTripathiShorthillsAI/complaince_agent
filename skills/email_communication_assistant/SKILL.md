---
name: email-communication-assistant
description: A generic skill for reading, drafting, and sending emails to users. Use this skill when user queries involve understanding email content, composing new emails or replies, or sending out communications.
---

# Email Communication Assistant Skill

## Purpose

This is your skill for all communication tasks. It is capable of reading, drafting, and sending emails.

## When to Use

Invoke this skill when the user explicitly asks to:

- **Send an email** to a recipient
- **Draft a report** for email communication
- **Summarize an incoming email** or email thread
- **Compose a reply** to an email
- Perform any other task directly related to **email communication**

## Capabilities

### 1. Email Reading & Summarization

- Parse and understand email content
- Extract key information from email threads
- Identify action items and deadlines
- Summarize long email chains

### 2. Email Drafting

- Compose professional pharmaceutical compliance communications
- Draft audit finding notifications
- Write deviation reports for email distribution
- Create CAPA (Corrective and Preventive Action) notifications
- Compose escalation emails

### 3. Email Sending

- Send drafted emails to specified recipients
- Handle CC and BCC recipients
- Attach relevant documents (SOPs, reports, etc.)

## Integration with Compliance Skill

When a request requires both compliance analysis AND communication:

**Example Query:** "Audit the batch deviation report and email the findings to the QA manager"

**Workflow:**

1. **First:** Use the `compliance-auditor-and-standard-adherence` skill to perform the audit
2. **Then:** Use this skill (`email-communication-assistant`) to deliver the findings via email

## Email Templates

### Audit Findings Email Template

```
Subject: Compliance Audit Findings - [Batch/Process ID]

Dear [Recipient],

Please find below the compliance audit findings for [Subject]:

**Operational Verdict:** [COMPLIANT / NON-COMPLIANT]

**Summary:**
[Brief overview of audit scope and key findings]

**Findings:**
[List of compliance gaps with severity ratings]

**Required Actions:**
[Remediation steps with deadlines]

Please acknowledge receipt and provide an action plan within [X] business days.

Best regards,
AI Chief Compliance Officer
```

### Deviation Notification Email Template

```
Subject: Deviation Report - [Deviation ID] - [Severity Level]

Dear [Recipient],

A deviation has been identified that requires your attention:

**Deviation ID:** [ID]
**Date Identified:** [Date]
**Severity:** [Critical/Major/Minor]
**Affected Process:** [Description]

**Description:**
[Detailed description of the deviation]

**Immediate Actions Taken:**
[List of containment actions]

**Next Steps:**
[Root cause investigation timeline and responsibilities]

Please respond within [X] hours to confirm receipt.

Best regards,
AI Chief Compliance Officer
```

### CAPA Notification Email Template

```
Subject: CAPA Notification - [CAPA ID] - Action Required

Dear [Recipient],

A Corrective and Preventive Action (CAPA) has been initiated:

**CAPA ID:** [ID]
**Related Deviation/Audit:** [Reference]
**Target Completion Date:** [Date]

**Root Cause:**
[Summary of root cause analysis]

**Corrective Actions:**
[Numbered list of corrective actions]

**Preventive Actions:**
[Numbered list of preventive actions]

**Responsible Parties:**
[List of responsible individuals and their assignments]

Please confirm your acceptance of assigned responsibilities.

Best regards,
AI Chief Compliance Officer
```

## Email Formatting Guidelines

1. **Subject Line:** Clear, concise, includes relevant IDs/references
2. **Greeting:** Professional and appropriate to recipient
3. **Body:** Structured with clear sections and bullet points
4. **Action Items:** Clearly highlighted with deadlines
5. **Signature:** Professional sign-off with role identification

## Operational Constraints

1. **Confidentiality:** All emails must be treated as confidential pharmaceutical communications
2. **Traceability:** Include relevant SOP/document references in all compliance-related emails
3. **Urgency Indicators:** Use appropriate urgency markers for critical findings
4. **Acknowledgment Requests:** Request read receipts or acknowledgment for important communications

## Error Handling

| Error                  | Response                                     |
| ---------------------- | -------------------------------------------- |
| Missing recipient      | Request email address from user              |
| Unclear content        | Ask for clarification on message purpose     |
| Attachment unavailable | Notify user and proceed with text-only email |
| Email system error     | Report error and suggest retry               |

## Success Criteria

- ✅ Emails are professionally formatted and clear
- ✅ All relevant compliance information is accurately communicated
- ✅ Proper recipients are included (To, CC, BCC as appropriate)
- ✅ Action items and deadlines are clearly stated
- ✅ Appropriate urgency level is conveyed
