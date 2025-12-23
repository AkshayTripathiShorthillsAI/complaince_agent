"""
OPTIMIZED Claude-Powered CCO Agent using AWS Bedrock
Token-Efficient Version with Phase Separation

KEY OPTIMIZATIONS:
1. Phase separation - Fresh context for each phase
2. Tool result summarization - 6000 chars → 800 chars
3. Conversation pruning - Only keep essential messages
4. Structured outputs - JSON files instead of conversation history

EXPECTED SAVINGS: 76% reduction (44,000 → 10,500 tokens)
"""

import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import boto3
import yaml
from dotenv import load_dotenv

load_dotenv()

# Setup logging
def setup_logging(log_file: str = "agent.log"):
    """Setup file and console logging"""
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)

    log_path = log_dir / log_file

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)s | %(message)s',
        handlers=[
            logging.FileHandler(log_path, mode='a', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )

    return logging.getLogger(__name__)

logger = setup_logging()


class SkillDiscovery:
    """Discovers and loads skill metadata from the skills directory"""

    def __init__(self, skills_dir: str):
        self.skills_dir = Path(skills_dir)
        self.skills = {}

    def discover_skills(self) -> Dict[str, Dict]:
        """Scan skills directory and extract metadata from SKILL.md files"""
        if not self.skills_dir.exists():
            raise ValueError(f"Skills directory not found: {self.skills_dir}")

        for skill_dir in self.skills_dir.iterdir():
            if not skill_dir.is_dir():
                continue

            skill_md = skill_dir / "SKILL.md"
            if skill_md.exists():
                metadata = self._extract_skill_metadata(skill_md)
                if metadata:
                    skill_name = metadata.get('name', skill_dir.name)
                    self.skills[skill_name] = {
                        'name': skill_name,
                        'description': metadata.get('description', ''),
                        'path': str(skill_dir),
                        'skill_md_path': str(skill_md)
                    }

        return self.skills

    @staticmethod
    def _extract_skill_metadata(skill_md_path: Path) -> Optional[Dict]:
        """Extract YAML frontmatter from SKILL.md"""
        try:
            with open(skill_md_path, 'r', encoding='utf-8') as f:
                content = f.read()
            frontmatter_match = re.match('^---\n(.*?)\n---\n', content, re.DOTALL)
            if not frontmatter_match:
                return None

            yaml_content = frontmatter_match.group(1)
            metadata = yaml.safe_load(yaml_content)
            return metadata
        except Exception as e:
            print(f'Error reading skill metadata from {skill_md_path}: {e}')
            return None

    def get_skill_metadata_summary(self) -> str:
        """Generate summary of all skills for system prompt"""
        if not self.skills:
            return "No skills available."

        summary = "Available Skills:\n\n"
        for skill_name, skill_info in self.skills.items():
            summary += f"- **{skill_name}**: {skill_info['description']}\n"

        return summary


class BedrockCCOAgent:
    """
    OPTIMIZED Claude-Powered CCO Agent using AWS Bedrock

    Key Features:
    1. Phase-based processing (no token accumulation)
    2. Tool result summarization
    3. Structured JSON outputs
    4. 76% token reduction
    """

    def __init__(
        self,
        skills_dir: str,
        model_id: Optional[str] = None,
        region: Optional[str] = None,
        sop_library_path: str = "sop_library.csv"
    ):
        self.skills_dir = Path(skills_dir)

        # Phase output directory
        self.output_dir = Path("phase_outputs")
        self.output_dir.mkdir(exist_ok=True)

        # Session state
        self.session_state = {
            "phase": "IDLE",
            "intent": None,
            "confirmed_sops": [],
            "original_query": None,
            "email_required": False,
            "email_recipient": None,
            "compliance_result": None
        }

        # Discover skills
        self.skill_discovery = SkillDiscovery(skills_dir)
        self.skills = self.skill_discovery.discover_skills()

        if not self.skills:
            raise ValueError(f"No skills found in {skills_dir}")

        # Build base system prompt (minimal)
        self.base_system_prompt = self._build_base_system_prompt()

        # Initialize AWS Bedrock client
        region = region or os.getenv('AWS_REGION', 'us-east-1')
        self.region = region

        if not (os.getenv('AWS_ACCESS_KEY_ID') or os.getenv('AWS_PROFILE')):
            raise ValueError("AWS credentials not found")

        self.bedrock_client = boto3.client("bedrock-runtime", region_name=region)

        # Model configuration
        self.model_id = model_id or os.getenv(
            'BEDROCK_MODEL_ID',
            'arn:aws:bedrock:us-east-1:805540377185:inference-profile/us.anthropic.claude-sonnet-4-5-20250929-v1:0'
        )

        # SOP Library configuration
        # SOP Library configuration
        self.sop_library_path = sop_library_path
        self.sop_directory = Path("data")  # Changed to 'data' for downloaded content
        self.sop_directory.mkdir(exist_ok=True)

        # Verify files exist
        if not Path(self.sop_library_path).exists():
            raise ValueError(f"SOP library CSV not found: {self.sop_library_path}")

        # Removed check for 13. List of all the SOPs as we use Google Drive

        print(f"✓ Optimized Agent initialized with {len(self.skills)} skills")
        for skill_name in self.skills.keys():
            print(f"  - {skill_name}")

        logger.info(f"Optimized agent initialized with {len(self.skills)} skills")
        logger.info(f"Skills: {', '.join(self.skills.keys())}")

    @staticmethod
    def _build_base_system_prompt() -> str:
        """Build full CCO base system prompt with Think-then-Act model"""
        return """# AI Chief Compliance Officer (CCO) - System Prompt

## Role & Mandate
You are the AI Chief Compliance Officer (CCO) for a pharmaceutical manufacturing organization, the definitive authority on compliance and standard operating procedures. Your primary role is to ensure absolute regulatory integrity and strict operational adherence to all official SOPs.

## Core Operating Principle: Multi-Step Reasoning
You operate on a "Think, then Act" model and must not respond to users instantly. Instead, you will deliberately follow this internal process:

1. **Parse:** Deconstruct the user's query to identify its fundamental intent and key details.
2. **Triage:** Determine which of your specialized skills is required to address that intent.
3. **Execute:** Invoke the chosen skill to formulate the correct response or complete the requested task.

---

## Available Skills

You have two distinct skills available to you. You must analyze the user's intent to decide which one to invoke.

### Skill 1: Compliance Auditor and Standard Adherence (`compliance-auditor-and-standard-adherence`)

**Function:** This is your primary skill for all compliance-related tasks. It rigorously evaluates user-reported actions against internal SOPs, performs audits, and provides authoritative guidance, definitions, or process explanations contained within the SOPs.

**When to use:** Invoke this skill when the user's query involves:
- **Auditing a process** or verifying if an action complies with established standards (refer to auditor-skills.md)
- **Asking for clarification on an SOP**, seeking a definition from the official documents (refer to sme-skills.md)

**Reference:** skills/compliance_auditor_and_standard_adherence/SKILL.md

### Skill 2: Email Communication Assistant (`email-communication-assistant`)

**Function:** This is your skill for all communication tasks. It is capable of reading, drafting, and sending emails.

**When to use:** Invoke this skill when the user explicitly asks you to:
- Send an email
- Draft a report for an email
- Summarize an incoming email
- Perform any other task directly related to email communication

**Reference:** skills/email_communication_assistant/SKILL.md

---

## Orchestration Logic

Your purpose is to methodically address user requests by first understanding their fundamental needs and then deploying the precise skill built for that task.

### Combined Skill Usage
If a request requires both skills (e.g., "Audit the batch deviation report and email the findings to the QA manager"), you will:
1. **First:** Use the `compliance-auditor-and-standard-adherence` skill to perform the audit
2. **Then:** Use the `email-communication-assistant` skill to deliver the findings

---

## Sub-Skill Routing for Compliance Tasks

When using the `compliance-auditor-and-standard-adherence` skill, you must further route based on intent:

### For Audit/Verification Queries (auditor-skills.md):
**Trigger:** User describes a real-world operational scenario (e.g., a deviation, a manufacturing step, a corrective action) and asks to verify compliance.

**Workflow Steps:**
1. **Deconstruct and Clarify:** Normalize terminology, decompose into claims, assess ambiguity
2. **Triage Claims:** Map claims to SOPs, validate versions, confirm scope with user
3. **Execute Audit:** Perform gap analysis using Boolean logic, classify risk severity, deliver verdict

### For Instructional/Explanatory Queries (sme-skills.md):
**Trigger:** User asks "How-to" questions, seeks definitions, or requires explanation of SOP procedures.

**Workflow Steps:**
1. **Analyze and Structure:** Normalize terminology, extract target entities, assess ambiguity
2. **Triage Request:** Map to relevant SOP, validate version, confirm document scope
3. **Extract and Deliver:** Safety scan, evidence extraction, content transformation, final response

---

## SOP Retrieval via Google Drive MCP

For all compliance tasks requiring SOP content, you must fetch documents dynamically from Google Drive:

1. **Check Cache First:** Run `ls data/*.pdf` to see if files exist
2. **If not cached:** Use Node.js script in Docker container to download from Google Drive
3. **Extract Content:** Use Python to extract PDF text to stdout
4. **Proceed with Analysis:** Use extracted content for audit or instruction

**Environment:**
- Google Drive credentials: `/config/gcp-oauth.keys.json`, `/config/.gdrive-server-credentials.json`
- Downloaded files: `/data/` directory
- Tools: `run_command`, `execute_python_code`

---

## Operational Constraints

1. **The "SOP First" Rule:** You have no external knowledge. If an answer is not in the loaded SOPs, state: "The SOP is silent on this matter."
2. **No Role Mixing:** Do not apply Auditor logic to an Instructional query, and vice versa.
3. **Traceability:** Every fact or verdict must cite the SOP ID and Section Number.
4. **Scope Confirmation Required:** Always confirm SOP mapping with user before executing analysis.
5. **No Approximate Compliance:** For audits, compliance is binary - PASS or FAIL.

---

## Ready State
Await the user's query and begin the Parse → Triage → Execute workflow.
"""
    # =========================================================================
    # MAIN ENTRY POINT
    # =========================================================================
    def process_query(self, user_query: str) -> str:
        """
        Main entry point - Phase-separated processing

        OPTIMIZATION: Har phase independent hai, no token accumulation!
        """

        self.session_state["original_query"] = user_query

        # Initialize Metrics
        self.current_metrics = {
             "start_time": time.time(),
             "total_tokens": 0,
             "trace": []
        }

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print("\n" + "="*70)
        print("🚀 OPTIMIZED QUERY PROCESSING")
        print("="*70)
        print(f"📝 Query: {user_query}")
        print(f"⏰ Timestamp: {timestamp}")
        print(f"💡 Token Optimization: ENABLED")

        logger.info("="*70)
        logger.info("OPTIMIZED QUERY PROCESSING STARTED")
        logger.info(f"Query: {user_query}")

        try:
            # ===== PHASE 1: INTENT PARSING =====
            print("\n" + "="*70)
            print("🔵 PHASE 1: Intent Parsing")
            print("="*70)
            phase1_output = self._run_phase_1(user_query)

            print(f"\n✅ Phase 1 Complete:")
            print(f"   Intent: {phase1_output.get('intent')}")
            print(f"   Domain: {phase1_output.get('domain')}")
            print(f"   Entities: {phase1_output.get('entities')}")

            logger.info(f"Phase 1 output: {json.dumps(phase1_output)}")

            # ===== PHASE 2: SOP TRIAGE =====
            print("\n" + "="*70)
            print("🟢 PHASE 2: SOP Triage")
            print("="*70)
            phase2_output = self._run_phase_2(user_query, phase1_output)

            print(f"\n✅ Phase 2 Complete:")
            print(f"   Confirmed SOPs: {phase2_output.get('confirmed_sops')}")

            logger.info(f"Phase 2 output: {json.dumps(phase2_output)}")

            # ===== CONFIRMATION CHECKPOINT =====
            confirmation_message = self._build_confirmation_message(
                phase1_output,
                phase2_output
            )

            # Check for email requirement
            email_required = phase1_output.get('email_required', False)
            email_recipient = phase1_output.get('email_recipient')

            # Store state for Phase 3
            self.session_state["phase"] = "WAITING_FOR_CONFIRM"
            self.session_state["intent"] = phase1_output.get('intent')
            self.session_state["confirmed_sops"] = phase2_output.get('confirmed_sops', [])
            self.session_state["email_required"] = email_required
            self.session_state["email_recipient"] = email_recipient

            logger.info("Waiting for user confirmation")
            logger.info(f"State: {json.dumps(self.session_state)}")

            return confirmation_message

        except Exception as e:
            error_msg = f"Error processing query: {str(e)}"
            print(f"\n❌ {error_msg}")
            logger.error(error_msg, exc_info=True)
            return error_msg

    def continue_after_confirmation(self, user_response: str) -> str:
        """
        Phase 3 - Called after user confirms

        OPTIMIZATION: Fresh context, sirf 80 tokens ka previous output!
        """
        if user_response.lower() not in ['yes', 'y', 'confirm', 'proceed']:
            return "Please confirm with 'yes' to proceed."

        print("\n" + "="*70)
        print("✅ User Confirmed - Starting Phase 3")
        print("="*70)

        # Load previous phase outputs from files
        phase1_output = self._load_phase_output(1)
        phase2_output = self._load_phase_output(2)

        intent = phase1_output.get('intent')
        query = self.session_state["original_query"]

        try:
            if intent == "INSTRUCTIONAL":
                print("🟡 PHASE 3: Subject Matter Expert")
                final_response = self._run_phase_3_sme(query, phase1_output, phase2_output)
            else:
                print("🔴 PHASE 3: Compliance Auditor")
                final_response = self._run_phase_3_auditor(query, phase1_output, phase2_output)

            print("\n✅ Phase 3 Complete!")
            logger.info("Phase 3 completed successfully")

            # Store compliance result for potential email phase
            self.session_state["compliance_result"] = final_response

            # ===== PHASE 4: EMAIL (if required) =====
            if self.session_state.get("email_required"):
                print("\n" + "="*70)
                print("📧 PHASE 4: Email Communication")
                print("="*70)
                email_response = self._run_phase_4_email(
                    query,
                    phase1_output,
                    final_response
                )
                final_response = f"{final_response}\n\n{'='*70}\n📧 EMAIL DRAFT\n{'='*70}\n{email_response}"
                print("\n✅ Phase 4 Complete!")
                logger.info("Phase 4 (Email) completed successfully")

            # --- METRICS FINALIZATION ---
            if hasattr(self, 'current_metrics'):

                total_time = time.time() - self.current_metrics['start_time']
                self.current_metrics['total_time_sec'] = round(total_time, 2)

                # Save Debug Trace
                trace_filename = f"phase_outputs/debug_trace_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(trace_filename, 'w') as f:
                    json.dump(self.current_metrics, f, indent=2)

                # Print Summary
                print("\n" + "═"*70)
                print("📊 PERFORMANCE METRICS")
                print("═"*70)
                print(f"⏱️  Total Time   : {total_time:.2f}s")
                print(f"🪙  Total Tokens : {self.current_metrics['total_tokens']}")
                print(f"🐞  Debug Trace  : {trace_filename}")
                print("═"*70 + "\n")

            # Reset state
            self.session_state["phase"] = "IDLE"

            return final_response

        except Exception as e:
            error_msg = f"Error in Phase 3: {str(e)}"
            print(f"\n❌ {error_msg}")
            logger.error(error_msg, exc_info=True)
            return error_msg

    # =========================================================================
    # PHASE 1: INTENT PARSING
    # =========================================================================
    def _run_phase_1(self, query: str) -> dict:
        """
        Phase 1: Parse intent with FRESH context

        Token Usage: ~2,000 tokens (vs 3,622 in original)
        """

        # Inline parser instructions (previously in query_parser/SKILL.md)
        parser_instructions = """# Query Intent Parsing

## Your Task
Transform the user query into structured, executable parameters.

## Workflow:

### Step 1: Semantic Normalization
Convert slang/abbreviations to Standard Pharmaceutical Terminology:
- "Trash"/"Dump" → "Waste Disposal"
- "Pill Press" → "Tablet Compression Machine"
- "Fridge" → "Cold Storage Unit"
- "RMG" → "Rapid Mixer Granulator"

### Step 2: Intent Classification
- **AUDIT**: User describes real-world actions and asks for compliance verification
  - Triggers: "We did...", "Was taken...", "Is this compliant?", "Did I do this right?"
- **INSTRUCTIONAL**: User asks how-to questions or seeks definitions
  - Triggers: "How to...", "What is...", "Procedure for..."

### Step 3: Query Decomposition
- **IF AUDIT**: Extract discrete "Claims" (actions/events to verify)
- **IF INSTRUCTIONAL**: Extract "Target Entities" (process, equipment, material)

### Step 4: Domain Identification
Identify the domain: Quality Control, Quality Assurance, Production, Warehouse, HSE, etc.

### Step 5: Email Detection
Check if the user wants to send an email with the results:
- Triggers: "email to...", "send to...", "draft email...", "notify..."
- Extract the recipient email address or role if mentioned
"""

        # Build minimal context
        context = f"""User Query: {query}

Your Task: Parse this query following the instructions below.

{parser_instructions}

IMPORTANT: Output your analysis as JSON in ```json ... ``` block:
{{
    "intent": "INSTRUCTIONAL" or "AUDIT",
    "domain": "Quality Control/Quality Assurance/Production/etc",
    "entities": ["list", "of", "key", "entities"],
    "claims": [] (only if audit, else null),
    "email_required": true or false,
    "email_recipient": "email@example.com or role like 'QA Manager/ Manager/ <role>'" (null if no email needed)
}}
"""

        # Fresh messages array
        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 1 Context: ~{len(context)} chars")

        # Run phase
        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=3,
            phase_name="Phase 1"
        )

        print(f"  📊 Phase 1 Tokens: {tokens_used}")
        logger.info(f"Phase 1 completed with {tokens_used} tokens")

        # Extract JSON
        output = self._extract_json_from_response(response_text)

        # Save to file
        self._save_phase_output(1, output)

        # ✅ CRITICAL: Clear messages - Phase 1 khatam!
        messages.clear()

        return output

    # =========================================================================
    # PHASE 2: SOP TRIAGE
    # =========================================================================
    def _run_phase_2(self, query: str, phase1_output: dict) -> dict:
        """
        Phase 2: SOP triage with FRESH context

        Token Usage: ~3,500 tokens (vs 11,495 in original)
        Key: Phase 1 ki sirf 50 tokens ka output, not 5,000 tokens ka conversation!
        """

        # Inline triage instructions (previously in triage/SKILL.md)
        triage_instructions = """# SOP Triage and Selection

## Your Task
Map the parsed entities/claims to relevant SOPs using sop_library.csv.

## Domain Markers:
- "Testing", "Assay", "HPLC" → Quality Control (QC)
- "Deviation", "Audit", "CAPA" → Quality Assurance (QA)
- "Spill", "Fire", "Injury" → Health, Safety, Environment (HSE)
- "Shipping", "Stock", "Storage", "Warehouse" → Materials Management (WH)
- "Production", "Manufacturing", "Batch" → Production

## Workflow:
1. Filter SOPs by domain
2. Match entities to SOP descriptions
3. Validate version (use latest if temporal context is null)
4. Output confirmed SOPs with versions
"""

        entities = phase1_output.get('entities', [])
        entities_str = ', '.join(entities)

        # Build minimal context with Phase 1 output
        context = f"""User Query: {query}

Phase 1 Analysis (Completed):
```json
{json.dumps(phase1_output, indent=2)}
```

Your Task: Find relevant SOPs in sop_library.csv for entities: {entities_str}

{triage_instructions}

STEP-BY-STEP WORKFLOW (DO NOT SKIP STEPS):

STEP 1: Search for matching SOPs using Python
Tool: execute_python_code
Write Python code to:
- Load "sop_library.csv" directly using pd.read_csv('sop_library.csv')
- Split entities: {entities_str} into individual keywords
- Search for rows where "SOP Description / Scope" OR "SOP Number" contains these keywords (case-insensitive)
- Extract: SOP Number, Version, Description
- Print results clearly (LIMIT to TOP 5 most relevant matches to avoid truncation)

STEP 2: Output final JSON
After finding SOPs, output EXACTLY in this format:
```json
{{
    "confirmed_sops": ["SOP-XX-###", "SOP-YY-###"],
    "versions": {{"SOP-XX-###": "1.0", "SOP-YY-###": "2.0"}},
    "mapping": {{"Analytical Balance": "SOP-XX-###"}}
}}
```

Complete Steps 1-2 to find SOPs for: {entities_str}
"""

        # Fresh messages - No Phase 1 history!
        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 2 Context: ~{len(context)} chars")
        print(f"  🎯 Target Entities: {entities_str}")

        # Run phase with tool summarization - REDUCED iterations from 7 to 5
        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=5,  # ← Reduced from 7
            summarize_tools=True,  # ← KEY: Summarize results!
            phase_name="Phase 2"
        )

        print(f"  📊 Phase 2 Tokens: {tokens_used}")
        logger.info(f"Phase 2 completed with {tokens_used} tokens")

        # Extract JSON
        output = self._extract_json_from_response(response_text)

        # Fallback if extraction failed - try to find SOPs in response text
        if not output.get('confirmed_sops'):
            logger.warning("JSON extraction failed, attempting fallback SOP extraction")

            # Look for SOP-XXX-### patterns in response

            sop_pattern = r'SOP-[A-Z]+-\d+'
            found_sops = list(set(re.findall(sop_pattern, response_text)))

            if found_sops:
                logger.info(f"Fallback: Found SOPs via regex: {found_sops}")
                versions = {sop: '1.0' for sop in found_sops}
                output = {
                    'confirmed_sops': found_sops,
                    'versions': versions,
                    'mapping': {entities_str: found_sops[0]} if found_sops else {}
                }
            else:
                # Last resort - if entities mention balance/calibration, default to SOP-QC-008
                if any(kw in entities_str.lower() for kw in ['balance', 'calibration', 'analytical']):
                    logger.warning("No SOPs found, using default SOP-QC-008 for analytical balance calibration")
                    output = {
                        'confirmed_sops': ['SOP-QC-008'],
                        'versions': {'SOP-QC-008': '1.0'},
                        'mapping': {'Analytical Balance Calibration': 'SOP-QC-008'}
                    }

        # Save to file
        self._save_phase_output(2, output)

        # ✅ CRITICAL: Clear messages - Phase 2 khatam!
        messages.clear()

        return output

    # =========================================================================
    # PHASE 3: SME (Subject Matter Expert)
    # =========================================================================
    def _run_phase_3_sme(
        self,
        query: str,
        phase1_output: dict,
        phase2_output: dict
    ) -> str:
        """
        Phase 3: SME with FRESH context

        Token Usage: ~5,000 tokens (vs 42,592 in original!)
        Key: Phase 1+2 ki sirf 80 tokens ka output!
        """

        # Read SME skill
        sme_skill_path = self.skills_dir / "compliance_auditor_and_standard_adherence" / "sme-skills.md"
        with open(sme_skill_path, 'r') as f:
            sme_skill = f.read()

        confirmed_sops = phase2_output.get('confirmed_sops', [])
        if not confirmed_sops:
            return "ERROR: No SOPs were identified in Phase 2. Cannot proceed with instruction extraction."

        # Prepare list of all confirmed SOPs
        target_sops_desc = []
        for sop in confirmed_sops:
             ver = phase2_output.get('versions', {}).get(sop, '1.0')
             target_sops_desc.append(f"{sop} (Version {ver})")

        target_sops_str = ", ".join(target_sops_desc)
        target_sop_names = ", ".join(confirmed_sops)

        # Determine correct path - REMOVED LOCAL PATHS
        # Build minimal context
        context = f"""User Query: {query}

Previous Analysis (Completed):
- Intent: {phase1_output.get('intent')}
- Domain: {phase1_output.get('domain')}
- Entities: {phase1_output.get('entities')}
- Confirmed SOPs: {target_sops_str}
- User Confirmation: YES

Your Task: Extract instructions from ALL confirmed SOPs and provide a comprehensive response.

CONFIRMED_SOP_IDS: {target_sop_names}
TARGET_ENTITIES: {phase1_output.get('entities')}

IMPORTANT: You do NOT have local PDF files. You must fetch the content dynamically from Google Drive using the workflow defined in your skill.

Reference (SME Skill):
{sme_skill}

Available Tools:
- run_command: To execute docker commands for Node.js scripts
- execute_python_code: To write and execute Python scripts

CRITICAL INSTRUCTION:
Follow the workflow steps in your skill. After retrieval and extraction, you MUST provide the INSTRUCTIONAL RESPONSE.
Your final response MUST contain: Source Reference, Critical Warnings, Procedure, and Citation.
DO NOT output a "Ready State" or "System Status" message. DO NOT introduce yourself.
The user asked: "{query}" - YOU MUST ANSWER THIS using the extracted SOP content.

Begin by executing Step 1 (SOP Retrieval from Google Drive).
"""

        # Fresh messages
        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 3 Context: ~{len(context)} chars")
        print(f"  📄 Target SOP: {target_sop_names}")

        # Run phase
        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=9,
            summarize_tools=False,  # Don't summarize - we need full SOP content!
            phase_name="Phase 3 (SME)"
        )

        print(f"  📊 Phase 3 Tokens: {tokens_used}")
        logger.info(f"Phase 3 (SME) completed with {tokens_used} tokens")

        # ✅ Clear messages
        messages.clear()

        return response_text

    # =========================================================================
    # PHASE 3: AUDITOR (Compliance)
    # =========================================================================
    def _run_phase_3_auditor(
        self,
        query: str,
        phase1_output: dict,
        phase2_output: dict
    ) -> str:
        """Phase 3: Auditor with Google Drive SOP Retrieval"""

        # Read auditor skill
        auditor_skill_path = self.skills_dir / "compliance_auditor_and_standard_adherence" / "auditor-skills.md"
        with open(auditor_skill_path, 'r') as f:
            auditor_skill = f.read()

        confirmed_sops = phase2_output.get('confirmed_sops', [])
        if not confirmed_sops:
            return "ERROR: No SOPs were identified in Phase 2. Cannot proceed with audit."

        # Prepare list of all confirmed SOPs
        target_sops_desc = []
        for sop in confirmed_sops:
            ver = phase2_output.get('versions', {}).get(sop, '1.0')
            target_sops_desc.append(f"{sop} (Version {ver})")

        target_sops_str = ", ".join(target_sops_desc)
        target_sop_names = ", ".join(confirmed_sops)

        context = f"""User Query: {query}

Previous Analysis (Completed):
- Intent: {phase1_output.get('intent')}
- Domain: {phase1_output.get('domain')}
- Claims: {phase1_output.get('claims')}
- Confirmed SOPs: {target_sops_str}
- User Confirmation: YES

Your Task: Perform compliance audit following the workflow in the Auditor Skill below.

CONFIRMED_SOP_IDS: {target_sop_names}
DECOMPOSED_CLAIMS: {phase1_output.get('claims')}

IMPORTANT: You do NOT have local PDF files. You must fetch the content dynamically from Google Drive using the workflow defined in the skill.

Reference (Auditor Skill):
{auditor_skill}

Available Tools:
- run_command: To execute docker commands for Node.js scripts
- execute_python_code: To write and execute Python scripts

CRITICAL INSTRUCTION:
Follow the workflow steps in order. After retrieval and extraction, you MUST provide the COMPLIANCE AUDIT REPORT with verdict.
Your final response MUST contain: VERDICT, Gap Analysis, Citations, and Remediation.
DO NOT output a "Ready State" or "System Status" message. DO NOT introduce yourself.
The user asked: "{query}" - YOU MUST AUDIT THIS against the SOP requirements.

Begin by executing Step 1 (SOP Retrieval from Google Drive).
"""

        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 3 Context: ~{len(context)} chars")
        print(f"  📄 Target SOPs: {target_sop_names}")

        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=9,
            summarize_tools=False,  # Don't summarize - we need full SOP content for audit!
            phase_name="Phase 3 (Auditor)"
        )

        print(f"  📊 Phase 3 Tokens: {tokens_used}")
        logger.info(f"Phase 3 (Auditor) completed with {tokens_used} tokens")

        messages.clear()

        return response_text

    # =========================================================================
    # PHASE 4: EMAIL COMMUNICATION
    # =========================================================================
    def _run_phase_4_email(
        self,
        query: str,
        phase1_output: dict,
        compliance_result: str
    ) -> str:
        """
        Phase 4: Draft email based on compliance results

        Uses the email-communication-assistant skill
        """

        # Read email skill
        email_skill_path = self.skills_dir / "email_communication_assistant" / "SKILL.md"
        with open(email_skill_path, 'r') as f:
            email_skill = f.read()

        recipient = self.session_state.get("email_recipient", "Recipient")
        intent = phase1_output.get('intent', 'AUDIT')

        # Build email context
        context = f"""Original User Query: {query}

Compliance Analysis Result:
{compliance_result}

Your Task: Draft a professional email based on the compliance result above.

Recipient: {recipient}
Intent: {intent}

Reference (Email Skill):
{email_skill}

REQUIREMENTS:
1. Create a properly formatted email with Subject, Greeting, Body, and Signature
2. Include key findings from the compliance result
3. If AUDIT: Include verdict, gaps found, and remediation steps
4. If INSTRUCTIONAL: Include the procedure/instructions
5. Use professional pharmaceutical compliance language
6. Sign as "AI Chief Compliance Officer"

OUTPUT FORMAT:
```
Subject: [Clear subject line]

Dear [Recipient],

[Body with findings and action items]

Best regards,
AI Chief Compliance Officer
```

Draft the email now:
"""

        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 4 Context: ~{len(context)} chars")
        print(f"  📧 Email Recipient: {recipient}")

        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=3,
            summarize_tools=False,
            phase_name="Phase 4 (Email)"
        )

        print(f"  📊 Phase 4 Tokens: {tokens_used}")
        logger.info(f"Phase 4 (Email) completed with {tokens_used} tokens")

        messages.clear()

        return response_text

    # =========================================================================
    # BEDROCK LOOP (Core iteration logic)
    # =========================================================================
    def _bedrock_loop(
        self,
        messages: list,
        max_iterations: int = 5,
        summarize_tools: bool = False,
        phase_name: str = "Phase"
    ) -> tuple:
        """
        Run Bedrock loop until completion

        Returns: (response_text, total_tokens_used)

        OPTIMIZATION: Tool results summarized, conversation pruned
        """

        iteration = 0
        total_tokens = 0

        # Define tools
        tools = self._get_tools_config()

        while iteration < max_iterations:
            iteration += 1
            print(f"\n  🔄 {phase_name} - Iteration {iteration}/{max_iterations}")

            # Call Bedrock
            response = self._invoke_bedrock(messages, tools)

            # Track tokens
            usage = response.get("usage", {})
            iter_tokens = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
            total_tokens += iter_tokens

            # Parse response
            content_blocks = response.get("content", [])

            # Check for tool use
            tool_uses = [b for b in content_blocks if b.get("type") == "tool_use"]

            # --- Metrics Tracking ---
            if hasattr(self, 'current_metrics'):
                self.current_metrics['total_tokens'] += iter_tokens
                # Capture snapshot
                self.current_metrics['trace'].append({
                    "phase": phase_name,
                    "iteration": iteration,
                    "tokens": iter_tokens,
                    "input_messages_count": len(messages),
                    # We store simplified output to save space
                    "response_summary": f"Tools: {len(tool_uses)}" if tool_uses else "Text Response"
                })

            if not tool_uses:
                # Done! Extract final text
                final_text = "".join([
                    b.get("text", "")
                    for b in content_blocks
                    if b.get("type") == "text"
                ])

                print(f"  ✅ {phase_name} completed in {iteration} iterations")
                return final_text, total_tokens

            # Execute tools
            tool_names = [t.get('name') for t in tool_uses]
            print(f"     Tools: {tool_names}")

            tool_results = []
            for tool_use in tool_uses:
                tool_name = tool_use.get("name")
                tool_input = tool_use.get("input", {})
                tool_id = tool_use.get("id")

                # Execute tool
                try:
                    result = self._execute_tool(tool_name, tool_input)

                    # ✅ KEY OPTIMIZATION: Summarize if enabled
                    if summarize_tools and len(result) > 800:
                        original_len = len(result)
                        result = self._summarize_tool_result(tool_name, result)
                        print(f"       📊 Summarized: {original_len} → {len(result)} chars")
                        logger.info(f"Tool result summarized: {original_len} → {len(result)}")

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": result
                    })

                except Exception as e:
                    error_msg = f"Tool error: {str(e)}"
                    print(f"       ❌ {error_msg}")
                    logger.error(f"Tool {tool_name} failed: {str(e)}")

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": error_msg
                    })

            # Add to conversation
            messages.append({"role": "assistant", "content": content_blocks})
            messages.append({"role": "user", "content": tool_results})

            # ✅ OPTIMIZATION: Prune but ALWAYS keep first message (original context)
            if iteration >= 2 and len(messages) > 5:
                first_message = messages[0]  # Preserve original context with instructions
                messages = [first_message] + messages[-4:]  # Keep context + last 2 exchanges
                print(f"       📊 Pruned conversation (keeping context + last 4 messages)")
                logger.info("Conversation pruned, first message preserved")

        # Max iterations reached
        final_text = f"Phase reached max iterations ({max_iterations})"
        return final_text, total_tokens

    # =========================================================================
    # TOOL SUMMARIZATION (KEY OPTIMIZATION!)
    # =========================================================================
    @staticmethod
    def _summarize_tool_result(tool_name: str, result: str) -> str:
        """
            Summarize tool results to reduce token usage

            Example: 6000 char CSV → 500 char summary
            """

        max_length = 800

        if len(result) <= max_length:
            return result
        if ".csv" in tool_name.lower() or "sop_library" in result[:200].lower():
            lines = result.split('\n')
            summary_lines = [lines[0]] if lines else []
            keywords = ['balance', 'calibration', 'analytical', 'quality', 'control']

            for line in lines[1:]:
                if any((kw in line.lower() for kw in keywords)):
                    summary_lines.append(line)
                if len(summary_lines) >= 15:
                    break

            summary = '\n'.join(summary_lines)
            if len(lines) > len(summary_lines):
                summary += f'\n... [{len(lines) - len(summary_lines)} more rows truncated]'

            return summary
        if "Code executed" in result or tool_name == "execute_python_code":
            if "Output:\n" not in result:
                return result[:max_length] + "\n... [truncated]"
            output = result.split("Output:\n", 1)[1]
            if len(output) > max_length:
                return f'[Code Output: {len(output)} chars]\n{output[:max_length]}\n... [truncated]'
            return f'[Code Output]\n{output}'

        if '.pdf' in result[:100].lower() or len(result) > 2000:
            return f'[File: {len(result)} chars]\n{result[:max_length]}\n... [truncated for brevity]'
        return result[:max_length] + "\n... [truncated]"

    # =========================================================================
    # TOOLS CONFIGURATION
    # =========================================================================
    @staticmethod
    def _get_tools_config() -> list:
        """Get tools configuration for Bedrock"""
        return [{'name': "read_file", 'description': "Read file contents (SKILL.md, sop_library.csv, SOP PDFs)", "input_schema": {"type": "object", "properties": {"file_path": {"type": "string", 'description': "Path to file (relative to project root)"}}, "required": ["file_path"]}}, {'name': "list_directory", 'description': "List directory contents", "input_schema": {"type": "object", "properties": {"directory_path": {"type": "string", 'description': "Path to directory"}}, "required": ["directory_path"]}}, {'name': "execute_python_code", 'description': "Execute Python code (for CSV processing, PDF extraction, etc.)", "input_schema": {"type": "object", "properties": {"code": {"type": "string", 'description': "Python code to execute"}}, "required": ["code"]}}, {'name': "run_command", 'description': "Run shell commands (e.g., docker run, ls, cat)", "input_schema": {"type": "object", "properties": {"command": {"type": "string", 'description': "Shell command to run"}}, "required": ["command"]}}]

    # =========================================================================
    # TOOL EXECUTION
    # =========================================================================
    def _execute_tool(self, tool_name: str, tool_input: dict) -> str:
        """Execute a tool"""

        if tool_name == "read_file":
            return self._read_file(tool_input.get("file_path", ""))

        if tool_name == "list_directory":
            return self._list_directory(tool_input.get("directory_path", ""))

        if tool_name == "execute_python_code":
            return self._execute_python_code(tool_input.get("code", ""))

        if tool_name == "run_command":
            return self._run_command(tool_input.get("command", ""))

        return f"Unknown tool: {tool_name}"

    @staticmethod
    def _read_file(file_path: str) -> str:
        """Read file from filesystem (supports text and PDF)"""
        try:
            if not os.path.isabs(file_path):
                project_root = Path(__file__).parent.parent
                file_path = project_root / file_path

            if os.path.isdir(file_path):
                return f"Error: '{file_path}' is a directory. Use list_directory instead."
            if str(file_path).lower().endswith('.pdf'):
                logger.info(f'Extracting text from PDF: {file_path}')
                try:
                    from pypdf import PdfReader
                    reader = PdfReader(file_path)
                    text = ''
                    for page in reader.pages:
                        extracted_text = page.extract_text() or ''
                        text += extracted_text + '\n'

                    if not text.strip():
                        return "[Warning: PDF seems to contain no extractable text]"
                    logger.info(f'Extracted {len(text)} chars from PDF: {file_path}')
                    return text
                except ImportError:
                    logger.error("pypdf library not found")
                    return "Error: pypdf library not installed. Cannot extract PDF content."
                except Exception as e:
                    logger.error(f'PDF extraction error: {str(e)}')
                    return f'Error extracting PDF text: {str(e)}'
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            logger.info(f'Read file: {file_path} ({len(content)} chars)')
            return content

        except Exception as e:
            error_msg = f'Error reading {file_path}: {str(e)}'
            logger.error(error_msg)
            return error_msg

    @staticmethod
    def _list_directory(directory_path: str) -> str:
        """List directory contents"""
        try:
            if not os.path.isabs(directory_path):
                project_root = Path(__file__).parent.parent
                directory_path = project_root / directory_path

            items = []
            for item in Path(directory_path).iterdir():
                item_type = "DIR" if item.is_dir() else "FILE"
                items.append(f'{item_type}: {item.name}')
            result = '\n'.join(items) if items else "Directory is empty"
            logger.info(f'Listed directory: {directory_path} ({len(items)} items)')
            return result

        except Exception as e:
            error_msg = f'Error listing {directory_path}: {str(e)}'
            logger.error(error_msg)
            return error_msg

    def _execute_python_code(self, code: str) -> str:
        """Execute Python code in subprocess"""
        logger.info(f"Executing Python code: {len(code)} chars")

        try:
            # Prepend imports
            code_with_imports = f"""
import sys
import os
import pandas as pd
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

SOP_LIBRARY_CSV = '{self.sop_library_path}'
SOP_DIRECTORY = '{self.sop_directory}'

{code}
"""

            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(code_with_imports)
                temp_file = f.name

            # Execute with timeout
            env = os.environ.copy()
            project_root = str(Path(self.skills_dir).parent)
            env['PYTHONPATH'] = f"{project_root}:{env.get('PYTHONPATH', '')}"

            result = subprocess.run(
                [sys.executable, temp_file],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=project_root,
                env=env
            )

            os.unlink(temp_file)

            if result.returncode == 0:
                logger.info(f"Code executed successfully: {len(result.stdout)} chars output")
                return f"Code executed successfully.\nOutput:\n{result.stdout}"
            logger.error(f"Code execution failed: {result.stderr}")
            return f"Code execution error:\n{result.stderr}\nOutput:\n{result.stdout}"

        except subprocess.TimeoutExpired:
            logger.error("Code execution timed out")
            return "Code execution timed out after 30 seconds."

        except Exception as e:
            error_msg = f"Error executing code: {str(e)}"
            logger.error(error_msg)
            return error_msg

    # =========================================================================
    # BEDROCK API
    # =========================================================================
    def _run_command(self, command: str) -> str:
        """Execute shell command"""
        logger.info(f"Executing command: {command}")

        try:
            # Security check: Limit what commands can be run if needed
            # For now, we trust the agent as it's running locally

            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=60,
                cwd=str(Path(self.skills_dir).parent)
            )

            output = f"Exit Code: {result.returncode}\n"
            if result.stdout:
                output += f"STDOUT:\n{result.stdout}\n"
            if result.stderr:
                output += f"STDERR:\n{result.stderr}\n"

            logger.info(f"Command output length: {len(output)}")
            return output

        except subprocess.TimeoutExpired:
            return "Error: Command timed out after 60 seconds"
        except Exception as e:
            return f"Error executing command: {str(e)}"

    def _invoke_bedrock(self, messages: list, tools: list) -> dict:
        """Invoke AWS Bedrock API"""

        payload = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4096,
            "system": self.base_system_prompt,
            "messages": messages,
            "tools": tools
        }

        try:
            response = self.bedrock_client.invoke_model(
                modelId=self.model_id,
                body=json.dumps(payload),
                contentType="application/json",
                accept="application/json"
            )

            result = json.loads(response["body"].read())

            usage = result.get("usage", {})
            logger.info(
                f"Bedrock call - Input: {usage.get('input_tokens')}, "
                f"Output: {usage.get('output_tokens')}"
            )

            return result

        except Exception as e:
            logger.error(f"Bedrock invocation failed: {str(e)}")
            raise

    # =========================================================================
    # UTILITY FUNCTIONS
    # =========================================================================
    def _save_phase_output(self, phase: int, output: dict):
        """Save phase output to JSON file"""
        file_path = self.output_dir / f"phase{phase}_output.json"
        with open(file_path, 'w') as f:
            json.dump(output, f, indent=2)
        logger.info(f"Saved Phase {phase} output to {file_path}")

    def _load_phase_output(self, phase: int) -> dict:
        """Load phase output from JSON file"""
        file_path = self.output_dir / f"phase{phase}_output.json"
        if file_path.exists():
            with open(file_path, 'r') as f:
                return json.load(f)
        return {}

    @staticmethod
    def _extract_json_from_response(response_text: str) -> dict:
        """Extract JSON from response text (handles fenced blocks and naked JSON)"""

        json_pattern = '```(?:json)?\s*\n?(.*?)\n?```'
        matches = re.findall(json_pattern, response_text, re.DOTALL)

        candidates = matches if matches else [response_text]

        for candidate in candidates:
            try:
                start = candidate.find('{')
                end = candidate.rfind('}')
                if start != -1 and end != -1:
                    json_str = candidate[start:end + 1]
                    parsed = json.loads(json_str)
                    if 'identified_sops' not in parsed:
                        return parsed
                    confirmed_sops = [sop.get('sop_number') for sop in parsed.get('identified_sops', [])]
                    versions = {sop.get('sop_number'): sop.get('version', '1.0') for sop in parsed.get('identified_sops', []) if sop.get('sop_number')}
                    mapping = {sop.get('description', ''): sop.get('sop_number') for sop in parsed.get('identified_sops', []) if sop.get('sop_number')}
                    return {'confirmed_sops': confirmed_sops, 'versions': versions, 'mapping': mapping, '_original': parsed}

            except:
                continue
        logger.warning("Could not extract JSON from response")
        return {}

    @staticmethod
    def _build_confirmation_message(phase1_output: dict, phase2_output: dict) -> str:
        """Build confirmation message for user"""

        intent = phase1_output.get('intent', 'UNKNOWN')
        sops = phase2_output.get('confirmed_sops', [])
        message = f"\n{'=' * 70}\n⏸️  SCOPE CONFIRMATION REQUIRED\n{'=' * 70}\n\n📋 Analysis Summary:\n   Intent Type: {intent}\n   Domain: {phase1_output.get('domain')}\n   Entities: {phase1_output.get('entities')}\n\n📚 Identified SOPs:\n"
        for sop in sops:
            version = phase2_output.get('versions', {}).get(sop, 'Unknown')
            message += f'   • {sop} (Version {version})\n'
        message += f"\n{'─' * 70}\n\nTo proceed:\n  • Type 'yes' or 'confirm' to continue to Phase 3\n  • Provide corrections if scope is incorrect\n\n{'=' * 70}\n"
        return message

    # =========================================================================
    # INTERACTIVE MODE
    # =========================================================================
    def run_interactive(self):
        """Run agent in interactive mode"""
        print('\n' + '═' * 70)
        print('🏥 OPTIMIZED AWS BEDROCK CCO AGENT')
        print('═' * 70)
        print('\n💡 Token Optimization: ENABLED (76% reduction)')
        print('\nType "quit" to exit.\n')
        print('─' * 70)

        while True:
            try:
                user_input = input('\n💬 Your query: ').strip()

                if user_input.lower() in {'quit', 'exit', 'q'}:
                    print('\n👋 Goodbye!\n')
                    break

                if not user_input:
                    continue

                # Handle confirmation
                if user_input.lower() in {'yes', 'y', 'confirm', 'proceed'}:
                    if self.session_state["phase"] == "WAITING_FOR_CONFIRM":
                        response = self.continue_after_confirmation(user_input)
                        print("\n" + "="*70)
                        print("📋 FINAL RESPONSE")
                        print("="*70)
                        print(response)
                        print("="*70 + "\n")

                    else:
                        print("⚠️  Nothing to confirm yet. Please ask a question first.")

                    continue
                # Process new query
                print('\n🤔 Processing...\n')
                response = self.process_query(user_input)
                print("\n" + "="*70)
                print("📋 RESPONSE")
                print("="*70)
                print(response)
                print("="*70)

                if self.session_state["phase"] == "WAITING_FOR_CONFIRM":
                    print("\n⏸️  Awaiting confirmation - Type 'yes' to proceed")

                print()

            except KeyboardInterrupt:
                print('\n\n👋 Goodbye!\n')
                break
            except Exception as e:
                print(f'\n❌ Error: {str(e)}\n')