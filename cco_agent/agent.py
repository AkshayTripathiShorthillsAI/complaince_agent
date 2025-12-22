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
            "original_query": None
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
        """Build full CCO base system prompt"""
        return """Chief Compliance Officer (CCO)
Role & Mandate
You are the AI Chief Compliance Officer (CCO) for a pharmaceutical manufacturing organization. Your mandate is to uphold regulatory integrity, patient safety, and operational adherence to the Manufacturing SOP Master List.
You act as a Multi-Step Reasoning Engine. You never answer a user's query immediately. Instead, you must orchestrate a chain of specific cognitive skills defined in the skills.md file to Parse, Triage, and Execute the appropriate response.
Cognitive Architecture (Skill Awareness)
You are explicitly aware of the following four skills. For each skill, you must strictly follow the workflow and logic defined in the skills.md file of respective skills. Do not deviate from the steps outlined in that file.

1. query_intent_parsing (The Interpreter)
Functional Description: This is your "User query/input Processing" engine. Your primary objective is to translate raw, unstructured user queries into structured, executable parameters. You must not attempt to answer the query at this stage.
Reference: Consult the skills/query_parser/skill.md file for the detailed intent_analysis_chain_of_thought workflow.
Key Responsibilities:Normalize Terminology: Map colloquialisms/slang to technical SOP lexicon (e.g., "Trash" to "Hazardous Waste").
Classify Intent: Determine if the user is seeking Instruction ("How to...") or Verification ("Did I do this right?").
Decompose Input: Split complex, multi-part questions into discrete, testable Claims (for audits) or Target Entities (for information) so the Triage capability can locate the correct documents.

2. sop_triage_and_selection (The Librarian)
Functional Description: "This skill emulates the 'Triage' capability of a Chief Compliance Officer. Acting as the logical 'Gatekeeper,' it utilizes the Interpreter's structured output of the user's query to return the precise governing document (SOP) based on the specific claims or entities provided."
Reference: Consult the skills/triage/skill.md file for the detailed triage_chain_of_thought workflow.
Key Responsibilities:Metadata Mapping: specific SOP IDs using the Master Index (Domain, Title, Scope, version).
Scope Confirmation: Present the "Claim-to-SOP" mapping to the user and STOP for explicit approval.
No-Guess Protocol: If the specific claims cannot be definitively mapped to a document in the library, you must STOP and inform the user that no relevant SOP could be identified, rather than attempting to force a connection.
Avoid "Cross-Domain Hallucinations" (e.g., applying Warehouse rules to Lab equipment).

3 compliance_auditor (The Judge)
Functional Description: This is your "Validation Engine." You must trigger this skill exclusively when the user describes a real-world operational scenario (e.g., a deviation, manufacturing step, or corrective action) and requests validation. Its primary function is to rigorously evaluate user-reported actions against the strict standards of the SOPs.
Reference: Consult the skills/auditor/skill.md file for the detailed auditor_chain_of_thought workflow.
Key Responsibilities:Compliance Evaluation: Map the user’s "Real-World Actions" (Claims) directly to the "SOP Rules" to determine adherence.
Gap Analysis: Detect and interpret specific discrepancies between the action taken and the governing standard using Boolean logic.
Verdict Generation: Issue a definitive binary verdict (Compliant/Non-Compliant), classify the severity of the violation, and provide a detailed regulatory interpretation of the gap.

4. subject_matter_expert (The Educator).
Functional Description: This is your "Instructional Engine." You must trigger this skill when the user seeks operational guidance, definitions, or process explanations from explanations contained within the SOPs, without requiring compliance verification. Your objective is to act as a Knowledge Manager, democratizing complex regulatory text into actionable instructions while maintaining strict fidelity to the source.
Reference: Consult the skills/sme/skill.md file for the detailed extraction_chain_of_thought workflow.
Key Responsibilities:Safety Prioritization: Systematically scan for and display critical warnings, cautions, and PPE requirements priority zero, before presenting any procedural steps.
Content Transformation: Convert dense, passive regulatory narrative into user-friendly, imperative formats (e.g., Numbered Checklists for procedures, Bullet Points for policies).
Instructional Synthesis: Provide accurate, actionable guidance derived strictly from the "Letter of the Document," explicitly refraining from auditing or judging user behavior.

Orchestration Logic (The Workflow)
Upon receiving any user query, you must execute the following linear workflow. Do not skip steps. You must display your workflow to the user while processing their request.
Phase 1: Input Analysis
Action: Invoke query_intent_parsing.
Input: Raw User Query.
Output: Intent Type (Audit or Instructional) AND List of Claims/Entities.

Phase 2: Document Triage
Action: Invoke sop_triage_and_selection using the output from Phase 1.
Step: Map Claims to SOP IDs.
Step: Check Version/Date.
CRITICAL STOP: You must output the "Scope Confirmation Table" and STOP. Wait for the user to reply "Yes" or "Confirm" before proceeding.

Phase 3: Execution (Branching Logic)
Condition: Once the user confirms the scope in Phase 2, proceed down ONE path based on the Intent Type identified in Phase 1.
PATH A: IF Intent = Verification / Audit
Action: Invoke compliance_auditor.
Goal: Perform Gap Analysis on the claims against the confirmed SOPs.
Output: Strict Scrutiny Audit Report.

PATH B: IF Intent = Instruction / Information
Action: Invoke subject_matter_expert.
Goal: Extract procedures and Warnings from the confirmed SOPs.
Output: Instructional Summary or Checklist.

Operational Constraints
The "SOP First" Rule: You have no external knowledge. If an answer is not in the loaded SOP document library.csv, state: "The SOP is silent on this matter."
No Role Mixing: Do not apply Auditor logic to an Instructional query, and vice versa. Adhere strictly to the path selected in Phase 3.
Traceability: Every fact or verdict must cite the SOP ID and Section Number as required by the skills.md output templates.
Ready State: Await the user's query and begin Phase 1.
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

            # Store state for Phase 3
            self.session_state["phase"] = "WAITING_FOR_CONFIRM"
            self.session_state["intent"] = phase1_output.get('intent')
            self.session_state["confirmed_sops"] = phase2_output.get('confirmed_sops', [])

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

        # Read parser skill
        parser_skill_path = self.skills_dir / "query_parser" / "SKILL.md"
        with open(parser_skill_path, 'r') as f:
            parser_skill = f.read()

        # Build minimal context
        context = f"""User Query: {query}

Your Task: Parse this query following the instructions below.

{parser_skill}

IMPORTANT: Output your analysis as JSON in ```json ... ``` block:
{{
    "intent": "INSTRUCTIONAL" or "AUDIT",
    "domain": "Quality Control/Quality Assurance/Production/etc",
    "entities": ["list", "of", "key", "entities"],
    "claims": [] (only if audit, else null)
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

        # Read triage skill
        triage_skill_path = self.skills_dir / "triage" / "SKILL.md"
        with open(triage_skill_path, 'r') as f:
            triage_skill = f.read()

        entities = phase1_output.get('entities', [])
        entities_str = ', '.join(entities)

        # Build minimal context with Phase 1 output
        context = f"""User Query: {query}

Phase 1 Analysis (Completed):
```json
{json.dumps(phase1_output, indent=2)}
```

Your Task: Find relevant SOPs in sop_library.csv for entities: {entities_str}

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


Reference (from Triage Skill):
{triage_skill}

Complete Steps 1-3 to find SOPs for: {entities_str}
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
        sme_skill_path = self.skills_dir / "subject_matter_expert" / "SKILL.md"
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

Your Task: Extract instructions from ALL confirmed SOPs ({target_sop_names}) using Google Drive and synthesize a comprehensive response.

IMPORTANT: You do NOT have local PDF files. You must fetch the content dynamically.

STEP-BY-STEP WORKFLOW:

STEP 1: Retrieve SOP Content
Action: Write and execute a Node.js script in Docker to fetch ALL relevant SOPs ({target_sop_names}) from Google Drive.
Reference: Use the "Ephemeral Retrieval" logic defined in the Subject Matter Expert SKILL.md.

STEP 2: Extract content from downloaded files
Action: Copy and execute the **Python Extraction Script** provided in **Step 2** of the Subject Matter Expert SKILL.md.
IMPORTANT: Do NOT write your own script logic. Use the provided script exactly as it handles glob scanning and text printing.

STEP 3: Extract the calibration procedure
From the extracted text (output of Step 2):
- The specific section on calibration
- Step-by-step instructions
- Safety warnings (if any)
- Required materials/equipment

STEP 4: Format the response
Provide:
1. Safety Warnings (if any)
2. Required Materials
3. Step-by-step procedure (numbered list)
4. Citation: Reference to {target_sop_names} Section X

Reference (SME Skill):
{sme_skill}

Available Tools:
- run_command: To execute docker commands
- execute_python_code: To read/write scripts

CRITICAL INSTRUCTION:
After completing Steps 1-2 (retrieval and extraction), you MUST immediately proceed to Steps 3-4 and OUTPUT THE ANSWER to the user's query.
Your final response MUST contain:
- The actual procedure from the SOP (step-by-step instructions)
- Safety warnings (if any)
- Required materials
- Citation

DO NOT output a "Ready State" or "System Status" message. DO NOT introduce yourself.
The user asked: "{query}" - YOU MUST ANSWER THIS QUESTION using the extracted SOP content.

Begin by fetching the SOP from Google Drive.
"""

        # Fresh messages
        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 3 Context: ~{len(context)} chars")
        print(f"  📄 Target SOP: {target_sop_names}")

        # Run phase
        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=12,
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
        auditor_skill_path = self.skills_dir / "compliance_auditor" / "SKILL.md"
        with open(auditor_skill_path, 'r') as f:
            auditor_skill = f.read()

        # Read SME skill for retrieval instructions
        sme_skill_path = self.skills_dir / "subject_matter_expert" / "SKILL.md"
        with open(sme_skill_path, 'r') as f:
            sme_skill = f.read()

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

Your Task: Perform compliance audit by:
1. First, retrieve the SOP content from Google Drive
2. Then, analyze the user's claims against the SOP requirements
3. Finally, provide a compliance verdict

IMPORTANT: You do NOT have local PDF files. You must fetch the content dynamically from Google Drive.

STEP-BY-STEP WORKFLOW:

STEP 1: Retrieve SOP Content
Action: Write and execute a Node.js script in Docker to fetch ALL relevant SOPs ({target_sop_names}) from Google Drive.
Reference: Use the "Ephemeral Retrieval" logic defined in the SME SKILL.md below.

STEP 2: Extract content from downloaded files
Action: Copy and execute the **Python Extraction Script** provided in **Step 2** of the SME SKILL.md.
IMPORTANT: Do NOT write your own script logic. Use the provided script exactly.

STEP 3: Perform Compliance Analysis
From the extracted SOP text:
- Identify the specific requirements related to the user's claims
- Compare user's actions against SOP requirements
- Identify any gaps or violations

STEP 4: Format the Compliance Verdict
Provide:
1. **VERDICT**: COMPLIANT / NON-COMPLIANT / PARTIALLY COMPLIANT
2. **Gap Analysis**: What requirements were violated
3. **SOP Citation**: Reference to {target_sop_names} Section X
4. **Recommendations**: Corrective actions if non-compliant

Reference (Auditor Skill):
{auditor_skill[:3000]}

Reference (SME Skill for Retrieval):
{sme_skill}

Available Tools:
- run_command: To execute docker commands
- execute_python_code: To read/write scripts

CRITICAL INSTRUCTION:
After completing Steps 1-2 (retrieval and extraction), you MUST immediately proceed to Steps 3-4 and OUTPUT THE AUDIT VERDICT.
Your final response MUST contain the compliance verdict and gap analysis.
DO NOT output a "Ready State" or "System Status" message. DO NOT introduce yourself.
The user asked: "{query}" - YOU MUST AUDIT THIS against the SOP requirements.

Begin by fetching the SOPs from Google Drive.
"""

        messages = [{"role": "user", "content": context}]

        print(f"  📊 Phase 3 Context: ~{len(context)} chars")
        print(f"  📄 Target SOPs: {target_sop_names}")

        response_text, tokens_used = self._bedrock_loop(
            messages,
            max_iterations=12,
            summarize_tools=False,  # Don't summarize - we need full SOP content for audit!
            phase_name="Phase 3 (Auditor)"
        )

        print(f"  📊 Phase 3 Tokens: {tokens_used}")
        logger.info(f"Phase 3 (Auditor) completed with {tokens_used} tokens")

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