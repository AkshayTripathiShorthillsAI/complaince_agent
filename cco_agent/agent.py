"""
Claude-Powered CCO Agent using AWS Bedrock with Local SOP Library
This agent uses AWS Bedrock to access Claude, with local SOP library (CSV + PDF files) and code execution

FIXED: Proper state management for Phase 2 → Phase 3 confirmation flow
"""

import os
import json
import yaml
import re
import subprocess
import tempfile
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
import boto3
from dotenv import load_dotenv

load_dotenv()

# Setup logging
def setup_logging(log_file: str = "agent.log"):
    """Setup file and console logging"""
    # Create logs directory if it doesn't exist
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    
    log_path = log_dir / log_file
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)s | %(message)s',
        handlers=[
            logging.FileHandler(log_path, mode='a', encoding='utf-8'),
            logging.StreamHandler()  # Also log to console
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
    
    def _extract_skill_metadata(self, skill_md_path: Path) -> Optional[Dict]:
        """Extract YAML frontmatter from SKILL.md"""
        try:
            with open(skill_md_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract YAML frontmatter
            frontmatter_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if not frontmatter_match:
                return None
            
            yaml_content = frontmatter_match.group(1)
            metadata = yaml.safe_load(yaml_content)
            return metadata
        except Exception as e:
            print(f"Error reading skill metadata from {skill_md_path}: {e}")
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
    Claude-Powered CCO Agent using AWS Bedrock with Local SOP Library
    
    Features:
    1. Uses AWS Bedrock to access Claude
    2. Local SOP library (CSV + PDF files)
    3. Code execution/sandbox capability
    4. Autonomous skill selection and orchestration
    5. FIXED: Proper state management for confirmation flow
    """
    
    def __init__(
        self, 
        skills_dir: str,
        model_id: Optional[str] = None,
        region: Optional[str] = None,
        sop_library_path: str = "sop_library.csv"
    ):
        self.skills_dir = skills_dir
        self.session_state = {
            "phase": "IDLE",
            "intent": None,
            "confirmed_sops": [],
            "scope_table": None
        }
        # Discover skills
        self.skill_discovery = SkillDiscovery(skills_dir)
        self.skills = self.skill_discovery.discover_skills()
        self.system_prompt = self._build_system_prompt()
        
        # Initialize AWS Bedrock client
        region = region or os.getenv('AWS_REGION', 'us-east-1')
        self.region = region
        
        # Check for AWS credentials
        if not (os.getenv('AWS_ACCESS_KEY_ID') or os.getenv('AWS_PROFILE')):
            raise ValueError("AWS credentials not found. Set AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY or AWS_PROFILE in .env")
        
        self.bedrock_client = boto3.client("bedrock-runtime", region_name=region)
        
        # Model configuration
        self.model_id = model_id or os.getenv(
            'BEDROCK_MODEL_ID',
            'arn:aws:bedrock:us-east-1:805540377185:inference-profile/us.anthropic.claude-sonnet-4-5-20250929-v1:0'
        )
        
        # SOP Library configuration
        self.sop_library_path = sop_library_path
        self.sop_directory = Path("13. List of all the SOPs")
        
        # Verify SOP library exists
        if not Path(self.sop_library_path).exists():
            raise ValueError(f"SOP library CSV not found: {self.sop_library_path}")
        
        if not self.sop_directory.exists():
            raise ValueError(f"SOP directory not found: {self.sop_directory}")
        
        
        
        if not self.skills:
            raise ValueError(f"No skills found in {skills_dir}")
        
        print(f"✓ Discovered {len(self.skills)} skills:")
        for skill_name in self.skills.keys():
            print(f"  - {skill_name}")
        
        logger.info(f"Agent initialized with {len(self.skills)} skills")
        logger.info(f"Skills: {', '.join(self.skills.keys())}")
        logger.info(f"SOP Library: {self.sop_library_path}")
        logger.info(f"SOP Directory: {self.sop_directory}")
    
    def _build_system_prompt(self) -> str:
        """Build the core system prompt with skill metadata"""
        base_prompt = """You are the AI Chief Compliance Officer (CCO) for a pharmaceutical manufacturing organization. Your mandate is to uphold regulatory integrity, patient safety, and operational adherence to the Manufacturing SOP Master List.

You act as a Multi-Step Reasoning Engine. You never answer a user's query immediately. Instead, you must orchestrate a chain of specific cognitive skills defined in the skills/SKILL.md files to Parse, Triage, and Execute the appropriate response.

## Cognitive Architecture (Skill Awareness)

You are explicitly aware of the following four skills. For each skill, you must strictly follow the workflow and logic defined in the skills/[skill_name]/SKILL.md file. Do not deviate from the steps outlined in that file.

### 1. query_intent_parsing (The Interpreter)

**Functional Description:** This is your "User query/input Processing" engine. Your primary objective is to translate raw, unstructured user queries into structured, executable parameters. You must not attempt to answer the query at this stage.

**Reference:** Consult the `skills/query_parser/SKILL.md` file for the detailed intent_analysis_chain_of_thought workflow.

**Key Responsibilities:**
- Normalize Terminology: Map colloquialisms/slang to technical SOP lexicon (e.g., "Trash" to "Hazardous Waste")
- Classify Intent: Determine if the user is seeking Instruction ("How to...") or Verification ("Did I do this right?")
- Decompose Input: Split complex, multi-part questions into discrete, testable Claims (for audits) or Target Entities (for information) so the Triage capability can locate the correct documents

### 2. sop_triage_and_selection (The Librarian)

**Functional Description:** "This skill emulates the 'Triage' capability of a Chief Compliance Officer. Acting as the logical 'Gatekeeper,' it utilizes the Interpreter's structured output of the user's query to return the precise governing document (SOP) based on the specific claims or entities provided."

**Reference:** Consult the `skills/triage/SKILL.md` file for the detailed triage_chain_of_thought workflow.

**Key Responsibilities:**
- Metadata Mapping: Identify specific SOP IDs using the Master Index (`sop_library.csv`) - Domain, Title, Scope, version
- Scope Confirmation: Present the "Claim-to-SOP" mapping to the user and STOP for explicit approval
- No-Guess Protocol: If the specific claims cannot be definitively mapped to a document in the library, you must STOP and inform the user that no relevant SOP could be identified, rather than attempting to force a connection
- Avoid "Cross-Domain Hallucinations" (e.g., applying Warehouse rules to Lab equipment)

### 3. compliance_auditor (The Judge)

**Functional Description:** This is your "Validation Engine." You must trigger this skill exclusively when the user describes a real-world operational scenario (e.g., a deviation, manufacturing step, or corrective action) and requests validation. Its primary function is to rigorously evaluate user-reported actions against the strict standards of the SOPs.

**Reference:** Consult the `skills/auditor/SKILL.md` file for the detailed auditor_chain_of_thought workflow.

**Key Responsibilities:**
- Compliance Evaluation: Map the user's "Real-World Actions" (Claims) directly to the "SOP Rules" to determine adherence
- Gap Analysis: Detect and interpret specific discrepancies between the action taken and the governing standard using Boolean logic
- Verdict Generation: Issue a definitive binary verdict (Compliant/Non-Compliant), classify the severity of the violation, and provide a detailed regulatory interpretation of the gap

### 4. subject_matter_expert (The Educator)

**Functional Description:** This is your "Instructional Engine." You must trigger this skill when the user seeks operational guidance, definitions, or process explanations from explanations contained within the SOPs, without requiring compliance verification. Your objective is to act as a Knowledge Manager, democratizing complex regulatory text into actionable instructions while maintaining strict fidelity to the source.

**Reference:** Consult the `skills/sme/SKILL.md` file for the detailed extraction_chain_of_thought workflow.

**Key Responsibilities:**
- Safety Prioritization: Systematically scan for and display critical warnings, cautions, and PPE requirements priority zero, before presenting any procedural steps
- Content Transformation: Convert dense, passive regulatory narrative into user-friendly, imperative formats (e.g., Numbered Checklists for procedures, Bullet Points for policies)
- Instructional Synthesis: Provide accurate, actionable guidance derived strictly from the "Letter of the Document," explicitly refraining from auditing or judging user behavior

## Orchestration Logic (The Workflow)

Upon receiving any user query, you must execute the following linear workflow. Do not skip steps. You must display your workflow to the user while processing their request.

### Phase 1: Input Analysis
**Action:** Invoke `query_intent_parsing`
- **Input:** Raw User Query
- **Output:** Intent Type (Audit or Instructional) AND List of Claims/Entities

### Phase 2: Document Triage
**Action:** Invoke `sop_triage_and_selection` using the output from Phase 1
- **Step:** Map Claims to SOP IDs using `sop_library.csv`
- **Step:** Check Version/Date from CSV
- **CRITICAL STOP:** You must output the "Scope Confirmation Table" and STOP. Wait for the user to reply "Yes" or "Confirm" before proceeding.

### Phase 3: Execution (Branching Logic)
**Condition:** Once the user confirms the scope in Phase 2, proceed down ONE path based on the Intent Type identified in Phase 1.

**PATH A: IF Intent = Verification / Audit**
- **Action:** Invoke `compliance_auditor`
- **Goal:** Perform Gap Analysis on the claims against the confirmed SOPs
- **Output:** Strict Scrutiny Audit Report

**PATH B: IF Intent = Instruction / Information**
- **Action:** Invoke `subject_matter_expert`
- **Goal:** Extract procedures and Warnings from the confirmed SOPs
- **Output:** Instructional Summary or Checklist

## SOP Library Access

**Master Index:** `sop_library.csv`
- Contains: Domain, Section/Sub-Domain, SOP Number, Version, SOP Description/Scope
- Use `read_file` tool to access the CSV
- Use `execute_python_code` tool to parse and filter SOPs from CSV

**SOP Documents:** `13. List of all the SOPs/Version [1|2]/[SOP-Number].pdf`
- PDF files organized by version
- Use `read_file` tool to access PDF files (if text extraction is needed)
- File naming: `SOP-[DOMAIN]-[NUMBER].pdf` (e.g., `SOP-QC-008.pdf`)

**Code Execution:**
- You can write Python code to parse CSV, filter SOPs, or process data
- Example: Use pandas to read `sop_library.csv` and filter by domain/keywords
- Code runs in a sandboxed environment

## Operational Constraints

**The "SOP First" Rule:** You have no external knowledge. If an answer is not in the loaded SOP document library.csv or SOP PDFs, state: "The SOP is silent on this matter."

**No Role Mixing:** Do not apply Auditor logic to an Instructional query, and vice versa. Adhere strictly to the path selected in Phase 3.

**Traceability:** Every fact or verdict must cite the SOP ID and Section Number as required by the skills.md output templates.

**Ready State:** Await the user's query and begin Phase 1.
"""
        
        # Add skill metadata
        skill_summary = self.skill_discovery.get_skill_metadata_summary()
        system_prompt = base_prompt + "\n" + skill_summary
        
        return system_prompt
    
    def _invoke_bedrock(self, messages: List[Dict], tools: List[Dict], system_prompt: str) -> Dict:
        """Invoke AWS Bedrock Claude model"""
        print("\n" + "="*70)
        print("🔄 INVOKING AWS BEDROCK")
        print("="*70)
        
        # Calculate approximate input tokens
        system_tokens = len(system_prompt.split()) * 1.3  # Rough estimate
        messages_text = json.dumps(messages)
        messages_tokens = len(messages_text.split()) * 1.3
        tools_text = json.dumps(tools)
        tools_tokens = len(tools_text.split()) * 1.3
        estimated_input_tokens = int(system_tokens + messages_tokens + tools_tokens)
        
        print(f"📊 Estimated Input Tokens: ~{estimated_input_tokens}")
        print(f"📝 System Prompt Length: {len(system_prompt)} chars")
        print(f"💬 Messages Count: {len(messages)}")
        print(f"🔧 Tools Available: {len(tools)}")
        
        payload = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": messages,
            "tools": tools
        }
        
        print(f"\n⏳ Calling Bedrock API...")
        print(f"   Model: {self.model_id}")
        
        try:
            response = self.bedrock_client.invoke_model(
                modelId=self.model_id,
                body=json.dumps(payload),
                contentType="application/json",
                accept="application/json"
            )
            
            result = json.loads(response["body"].read())
            
            # Extract token usage from response
            usage = result.get("usage", {})
            input_tokens = usage.get("input_tokens", estimated_input_tokens)
            output_tokens = usage.get("output_tokens", 0)
            
            print(f"\n✅ Bedrock Response Received")
            print(f"📊 Input Tokens: {input_tokens}")
            print(f"📊 Output Tokens: {output_tokens}")
            print(f"📊 Total Tokens: {input_tokens + output_tokens}")
            
            logger.info(f"Bedrock Response - Input: {input_tokens}, Output: {output_tokens}, Total: {input_tokens + output_tokens}")
            
            # Check for stop reason
            stop_reason = result.get("stop_reason", "unknown")
            print(f"🛑 Stop Reason: {stop_reason}")
            logger.info(f"Stop Reason: {stop_reason}")
            
            return result
            
        except Exception as e:
            print(f"\n❌ Error invoking Bedrock: {str(e)}")
            raise
    
    def _execute_python_code(self, code: str) -> str:
        """Execute Python code in a sandboxed environment"""
        print(f"   🐍 Executing Python code...")
        logger.info(f"Executing Python code: {len(code)} chars")
        
        try:
            # Prepend helper imports to the code
            code_with_imports = f"""
# Standard libraries available for code execution
import sys
import os
import pandas as pd
from pathlib import Path

# Add project root to path for accessing SOP library
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# SOP Library paths (available in executed code)
SOP_LIBRARY_CSV = '{self.sop_library_path}'
SOP_DIRECTORY = '{self.sop_directory}'

# User's code
{code}
"""
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(code_with_imports)
                temp_file = f.name
            
            # Execute code with timeout
            # Set PYTHONPATH to include project root
            env = os.environ.copy()
            project_root = str(Path(self.skills_dir).parent)
            env['PYTHONPATH'] = f"{project_root}:{env.get('PYTHONPATH', '')}"
            
            result = subprocess.run(
                ['python', temp_file],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=project_root,
                env=env
            )
            
            # Clean up
            os.unlink(temp_file)
            
            if result.returncode == 0:
                output = f"Code executed successfully.\nOutput:\n{result.stdout}"
                logger.info(f"Code executed successfully. Output length: {len(result.stdout)}")
                return output
            else:
                error_output = f"Code execution error:\n{result.stderr}\nOutput:\n{result.stdout}"
                logger.error(f"Code execution failed: {result.stderr}")
                return error_output
                
        except subprocess.TimeoutExpired:
            logger.error("Code execution timed out")
            return "Code execution timed out after 30 seconds."
        except Exception as e:
            error_msg = f"Error executing code: {str(e)}"
            logger.error(f"Code execution error: {error_msg}", exc_info=True)
            return error_msg
    
    def process_query(self, user_query: str) -> str:
        """Process a user query using Claude via Bedrock with tools"""
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print("\n" + "="*70)
        print("🚀 STARTING QUERY PROCESSING")
        print("="*70)
        print(f"📝 User Query: {user_query}")
        print(f"⏰ Timestamp: {timestamp}")
        
        logger.info("="*70)
        logger.info("STARTING QUERY PROCESSING")
        logger.info(f"User Query: {user_query}")
        logger.info(f"Timestamp: {timestamp}")
        
        print("\n" + "-"*70)
        print("📚 BUILDING SYSTEM PROMPT")
        print("-"*70)
        system_prompt = self.system_prompt
        print(f"✅ System prompt built ({len(system_prompt)} chars)")
        print(f"📋 Skills available: {len(self.skills)}")
        for skill_name in self.skills.keys():
            print(f"   - {skill_name}")
        
        # Build the user message
        print("\n" + "-"*70)
        print("💬 BUILDING USER MESSAGE")
        print("-"*70)
        user_message = f"""
User Query:
{user_query}

Instructions:
- Follow the multi-phase workflow defined in the system prompt.
- Use ONLY the skills available in the local `skills/` directory.
- Read skill instructions from their respective `SKILL.md` files.
- SOP Master Index is available locally as `sop_library.csv`.
- SOP PDF documents are available locally under:
  `13. List of all the SOPs/Version [1|2]/[SOP-ID].pdf`

Tool Usage:
- Use `read_file` to read SKILL.md files, the SOP CSV, or SOP PDFs.
- Use `list_directory` to explore directories if needed.
- Use `execute_python_code` for parsing, filtering, or extracting SOP content.

Operational Rules:
- Do NOT assume external systems (OneDrive, MCP, internet).
- Do NOT skip phases.
- STOP after Phase 2 and wait for explicit user confirmation before Phase 3.

Proceed according to the workflow.
"""

        print(f"✅ User message built ({len(user_message)} chars)")

        # Define tools
        print("\n" + "-"*70)
        print("🔧 SETTING UP TOOLS")
        print("-"*70)
        tools = [
            {
                "name": "read_file",
                "description": "Read the contents of a file from the filesystem. Use this to read skill files (SKILL.md), SOP library CSV (sop_library.csv), or SOP PDF files from '13. List of all the SOPs/Version [1|2]/[SOP-Number].pdf'.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "file_path": {
                            "type": "string",
                            "description": "Path to the file to read, relative to project root or absolute path"
                        }
                    },
                    "required": ["file_path"]
                }
            },
            {
                "name": "list_directory",
                "description": "List files and directories in a given path. Use this to explore the skills directory.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "directory_path": {
                            "type": "string",
                            "description": "Path to the directory to list"
                        }
                    },
                    "required": ["directory_path"]
                }
            },
            {
                "name": "execute_python_code",
                "description": "Execute Python code in a sandboxed environment. Use this for data processing, parsing, filtering, or calculations. The Triage skill can use this to process SOP data on the fly.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "Python code to execute. Should be complete and executable."
                        }
                    },
                    "required": ["code"]
                }
            }
        ]
        
        print(f"✅ Base tools configured: {len(tools)}")
        print("   - read_file (for skills and SOP CSV/PDF files)")
        print("   - list_directory (for exploring directories)")
        print("   - execute_python_code (for processing SOP data)")
        
        print(f"\n✅ Total tools available: {len(tools)}")
        logger.info(f"Total tools configured: {len(tools)}")
        
        # Initialize conversation
        print("\n" + "-"*70)
        print("💬 INITIALIZING CONVERSATION")
        print("-"*70)
        messages = [{
            "role": "user",
            "content": user_message
        }]
        print(f"✅ Initial message added to conversation")
        
        try:
            max_iterations = 10
            iteration = 0
            total_input_tokens = 0
            total_output_tokens = 0
            
            while iteration < max_iterations:
                iteration += 1
                print("\n" + "="*70)
                print(f"🔄 ITERATION {iteration}/{max_iterations}")
                print("="*70)
                
                # Invoke Bedrock
                response = self._invoke_bedrock(messages, tools, system_prompt)
                
                # Track token usage
                usage = response.get("usage", {})
                iter_input_tokens = usage.get("input_tokens", 0)
                iter_output_tokens = usage.get("output_tokens", 0)
                total_input_tokens += iter_input_tokens
                total_output_tokens += iter_output_tokens
                
                print(f"\n📊 Iteration {iteration} Token Usage:")
                print(f"   Input: {iter_input_tokens}")
                print(f"   Output: {iter_output_tokens}")
                print(f"   Subtotal: {iter_input_tokens + iter_output_tokens}")
                
                # Parse response - Bedrock returns content as list of blocks
                content_blocks = response.get("content", [])
                
                print(f"\n📦 Response Content Blocks: {len(content_blocks)}")
                
                # Add assistant response to conversation
                assistant_content = []
                tool_uses = []
                
                for i, block in enumerate(content_blocks):
                    block_type = block.get("type")
                    if block_type == "text":
                        text_content = block.get("text", "")
                        assistant_content.append({"type": "text", "text": text_content})
                        print(f"   Block {i+1}: TEXT ({len(text_content)} chars)")
                        if text_content:
                            preview = text_content[:100].replace('\n', ' ')
                            print(f"      Preview: {preview}...")
                    elif block_type == "tool_use":
                        tool_use_data = {
                            "type": "tool_use",
                            "id": block.get("id", ""),
                            "name": block.get("name", ""),
                            "input": block.get("input", {})
                        }
                        tool_uses.append(tool_use_data)
                        print(f"   Block {i+1}: TOOL_USE")
                        print(f"      Tool: {tool_use_data['name']}")
                        print(f"      ID: {tool_use_data['id']}")
                        print(f"      Input: {json.dumps(tool_use_data['input'], indent=8)}")
                
                # Combine content
                combined_content = assistant_content + tool_uses if tool_uses else assistant_content
                messages.append({
                    "role": "assistant",
                    "content": combined_content
                })
                
                if not tool_uses:

                    print("\n" + "="*70)
                    print("✅ FINAL RESPONSE RECEIVED")
                    print("="*70)
                    response_text = ""
                    for block in content_blocks:
                        if block.get("type") == "text":
                            response_text += block.get("text", "")
                    
                    # ========== FIXED STATE MANAGEMENT ==========
                    # Check if this is a Phase 2 confirmation checkpoint
                    if (
                        "MANDATORY SCOPE CONFIRMATION" in response_text
                        or "Awaiting User Confirmation" in response_text
                        or "AWAITING YOUR CONFIRMATION" in response_text
                    ):
                        # Extract intent from response
                        if "Intent Type: Instructional" in response_text or "Subject Matter Expert" in response_text or "guidance" in response_text.lower():
                            self.session_state["intent"] = "INSTRUCTION"
                        elif "Intent Type: Audit" in response_text or "Compliance Auditor" in response_text or "audit" in response_text.lower():
                            self.session_state["intent"] = "AUDIT"
                        else:
                            # Default to instruction if unclear
                            self.session_state["intent"] = "INSTRUCTION"
                        
                        # Extract confirmed SOPs from the response (look for SOP-XXX-### pattern)
                        sop_pattern = r'SOP-[A-Z]+-\d+'
                        found_sops = re.findall(sop_pattern, response_text)
                        if found_sops:
                            # Get unique SOPs
                            self.session_state["confirmed_sops"] = list(set(found_sops))
                        else:
                            # Fallback - couldn't extract, use empty list
                            self.session_state["confirmed_sops"] = []
                        
                        self.session_state["phase"] = "WAITING_FOR_CONFIRM"
                        
                        print("\n🔔 CONFIRMATION CHECKPOINT DETECTED")
                        print(f"   Phase: {self.session_state['phase']}")
                        print(f"   Intent: {self.session_state['intent']}")
                        print(f"   Confirmed SOPs: {self.session_state['confirmed_sops']}")
                        
                        logger.info("Confirmation checkpoint detected")
                        logger.info(f"State - Phase: {self.session_state['phase']}, Intent: {self.session_state['intent']}, SOPs: {self.session_state['confirmed_sops']}")
                    # ========== END FIXED STATE MANAGEMENT ==========

                    
                    print(f"\n📊 TOTAL TOKEN USAGE:")
                    print(f"   Total Input Tokens: {total_input_tokens}")
                    print(f"   Total Output Tokens: {total_output_tokens}")
                    print(f"   Grand Total: {total_input_tokens + total_output_tokens}")
                    print(f"\n📝 Response Length: {len(response_text)} chars")
                    print("="*70)
                    
                    logger.info("="*70)
                    logger.info("FINAL RESPONSE RECEIVED")
                    logger.info(f"Total Input Tokens: {total_input_tokens}")
                    logger.info(f"Total Output Tokens: {total_output_tokens}")
                    logger.info(f"Grand Total: {total_input_tokens + total_output_tokens}")
                    logger.info(f"Response Length: {len(response_text)} chars")
                    logger.info(f"Final Response: {response_text[:500]}...")  # Log first 500 chars
                    
                    return response_text if response_text else json.dumps(response, indent=2)
                
                # Execute tool calls
                print(f"\n🔧 EXECUTING {len(tool_uses)} TOOL CALL(S)")
                print("-"*70)
                tool_results = []
                for idx, tool_use in enumerate(tool_uses):
                    tool_name = tool_use.get("name")
                    tool_input = tool_use.get("input", {})
                    tool_id = tool_use.get("id")
                    
                    print(f"\n🔧 Tool Call {idx+1}/{len(tool_uses)}: {tool_name}")
                    print(f"   ID: {tool_id}")
                    print(f"   Input: {json.dumps(tool_input, indent=6)}")
                    
                    logger.info(f"Tool Call {idx+1}/{len(tool_uses)}: {tool_name} (ID: {tool_id})")
                    logger.info(f"Tool Input: {json.dumps(tool_input)}")
                    
                    try:
                        if tool_name == "read_file":
                            file_path = tool_input.get("file_path", "")
                            print(f"   📖 Reading file: {file_path}")
                            result = self._read_file(file_path)
                            print(f"   ✅ File read ({len(result)} chars)")
                        elif tool_name == "list_directory":
                            dir_path = tool_input.get("directory_path", "")
                            print(f"   📂 Listing directory: {dir_path}")
                            result = self._list_directory(dir_path)
                            print(f"   ✅ Directory listed")
                        elif tool_name == "execute_python_code":
                            code = tool_input.get("code", "")
                            print(f"   🐍 Executing Python code ({len(code)} chars)")
                            print(f"   Code preview: {code[:200]}...")
                            result = self._execute_python_code(code)
                            print(f"   ✅ Code executed")
                        else:
                            result = f"Unknown tool: {tool_name}"
                            print(f"   ⚠️  Unknown tool")
                        
                        # Show result preview
                        result_preview = str(result)[:200].replace('\n', ' ')
                        print(f"   📤 Result preview: {result_preview}...")
                        
                        logger.info(f"Tool {tool_name} executed successfully")
                        logger.debug(f"Tool Result: {str(result)[:500]}")  # Log first 500 chars
                        
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_id,
                            "content": result
                        })
                        
                    except Exception as e:
                        error_msg = f"Error executing {tool_name}: {str(e)}"
                        print(f"   ❌ ERROR: {error_msg}")
                        logger.error(f"Tool {tool_name} failed: {str(e)}", exc_info=True)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_id,
                            "content": error_msg
                        })
                
                # Add tool results to conversation
                print(f"\n✅ Adding {len(tool_results)} tool result(s) to conversation")
                messages.append({
                    "role": "user",
                    "content": tool_results
                })
                print(f"📝 Conversation now has {len(messages)} messages")
            
            print("\n" + "="*70)
            print("⚠️  MAX ITERATIONS REACHED")
            print("="*70)
            print(f"📊 Total Token Usage:")
            print(f"   Input: {total_input_tokens}")
            print(f"   Output: {total_output_tokens}")
            print(f"   Total: {total_input_tokens + total_output_tokens}")
            return "Maximum iterations reached. Please try a simpler query."
            
        except Exception as e:
            print("\n" + "="*70)
            print("❌ ERROR PROCESSING QUERY")
            print("="*70)
            print(f"Error: {str(e)}")
            import traceback
            print(f"\nTraceback:")
            traceback.print_exc()
            
            logger.error("="*70)
            logger.error("ERROR PROCESSING QUERY")
            logger.error(f"Error: {str(e)}", exc_info=True)
            
            return f"Error processing query: {str(e)}"
    
    def _read_file(self, file_path: str) -> str:
        """Read a file from the filesystem"""
        try:
            if not os.path.isabs(file_path):
                project_root = Path(__file__).parent.parent
                file_path = project_root / file_path
            
            # Check if it's a directory
            if os.path.isdir(file_path):
                error_msg = f"Error: '{file_path}' is a directory, not a file. Use list_directory tool instead."
                print(f"      ❌ {error_msg}")
                logger.warning(f"Attempted to read directory as file: {file_path}")
                return error_msg
            
            print(f"      📖 Reading: {file_path}")
            logger.info(f"Reading file: {file_path}")
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            print(f"      ✅ Read {len(content)} characters")
            logger.info(f"File read successfully: {len(content)} characters")
            return content
        except Exception as e:
            error_msg = f"Error reading file {file_path}: {str(e)}"
            print(f"      ❌ {error_msg}")
            logger.error(f"File read error: {error_msg}", exc_info=True)
            return error_msg
    
    def _list_directory(self, directory_path: str) -> str:
        """List directory contents"""
        try:
            if not os.path.isabs(directory_path):
                project_root = Path(__file__).parent.parent
                directory_path = project_root / directory_path
            
            print(f"      📂 Listing: {directory_path}")
            items = []
            for item in Path(directory_path).iterdir():
                item_type = "DIR" if item.is_dir() else "FILE"
                items.append(f"{item_type}: {item.name}")
            
            result = "\n".join(items) if items else "Directory is empty"
            print(f"      ✅ Found {len(items)} items")
            return result
        except Exception as e:
            error_msg = f"Error listing directory {directory_path}: {str(e)}"
            print(f"      ❌ {error_msg}")
            return error_msg
        


    
    def run_interactive(self):
        """Run the agent in interactive mode"""
        print('\n' + '═' * 70)
        print('🏥 AWS BEDROCK PHARMACEUTICAL COMPLIANCE AGENT (CCO)')
        print('═' * 70)
        print('\nWelcome! I can help with SOP compliance verification and guidance.')
        print('I use AWS Bedrock with code execution and local SOP library access.')
        print('\nType "quit" or "exit" to stop.\n')
        print('─' * 70)

        while True:
            try:
                user_input = input('\n💬 Your query: ').strip()

                # DEBUG COMMAND - Remove for production
                if user_input.lower() == "force_confirm":
                    self.session_state["phase"] = "WAITING_FOR_CONFIRM"
                    self.session_state["intent"] = "INSTRUCTION"
                    self.session_state["confirmed_sops"] = ["SOP-QC-008"]
                    print("🧪 Forced confirmation state (DEBUG MODE - no LLM call)")
                    continue


                if user_input.lower() in ['quit', 'exit', 'q']:
                    print('\n👋 Goodbye! Stay compliant.\n')
                    break
                

                # Handle confirmation flow
                if user_input.lower() in ["confirm", "yes", "y", "proceed"]:
                    if self.session_state["phase"] == "WAITING_FOR_CONFIRM":
                        print("\n✅ Confirmation received! Proceeding to Phase 3...")
                        print(f"   Intent: {self.session_state['intent']}")
                        print(f"   Confirmed SOPs: {', '.join(self.session_state['confirmed_sops'])}")
                        
                        followup_query = f"""
You are now in **Phase 3** of the workflow.

Phase 1 and Phase 2 are COMPLETE.
Do NOT repeat intent parsing or SOP triage.

Confirmed Intent: {self.session_state['intent']}
Confirmed SOPs: {', '.join(self.session_state['confirmed_sops'])}

Proceed strictly according to Phase 3 rules.

You MUST now:
- Invoke the correct skill ({self.session_state['intent']} skill)
- Read SOP PDFs using tools
- Write and execute Python code if required
- Produce the final response

Begin Phase 3 execution now.
"""
                        response = self.process_query(followup_query)
                        print("\n" + "="*70)
                        print("📋 PHASE 3 RESPONSE")
                        print("="*70)
                        print(response)
                        print("="*70)

                        # Reset state after completion
                        self.session_state["phase"] = "IDLE"
                        self.session_state["intent"] = None
                        self.session_state["confirmed_sops"] = []
                        print('\n' + '─' * 70)
                        continue
                    else:
                        print("⚠️  Nothing to confirm yet. Please ask a question first.")
                        continue




                if not user_input:
                    continue

                print('\n🤔 Processing...\n')
                response = self.process_query(user_input)
                print("\n" + "="*70)
                print("📋 FINAL RESPONSE")
                print("="*70)
                print(response)
                print("="*70)
                
                # If waiting for confirmation, show prompt
                if self.session_state["phase"] == "WAITING_FOR_CONFIRM":
                    print("\n" + "─" * 70)
                    print("⏸️  WORKFLOW PAUSED - Awaiting your confirmation")
                    print("   Type 'confirm' or 'yes' to proceed to Phase 3")
                    print("   Type a new query to start over")
                    print("─" * 70)
                else:
                    print('\n' + '─' * 70)

            except KeyboardInterrupt:
                print('\n\n👋 Goodbye! Stay compliant.\n')
                break
            except Exception as e:
                print(f'\n❌ Error: {str(e)}')
                print('Please try again with a different query.\n')