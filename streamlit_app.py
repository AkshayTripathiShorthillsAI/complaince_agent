WAITING_FOR_CONFIRM = "WAITING_FOR_CONFIRM"

import os
import sys
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from cco_agent.agent import BedrockCCOAgent

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================
st.set_page_config(
    page_title="AI Chief Compliance Officer",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================================
# CUSTOM CSS FOR ATTRACTIVE UI
# ============================================================================
st.markdown(
    """
<style>
    /* Main container styling */
    .main {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    }

    /* Header styling */
    .main-header {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 16px;
        margin-bottom: 2rem;
        box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);
    }

    .main-header h1 {
        color: white;
        font-size: 2.5rem;
        font-weight: 700;
        margin: 0;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
    }

    .main-header p {
        color: rgba(255,255,255,0.9);
        font-size: 1.1rem;
        margin-top: 0.5rem;
    }

    /* Card styling */
    .status-card {
        background: linear-gradient(145deg, #1e3a5f, #1a2f4a);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: 0 4px 15px rgba(0,0,0,0.2);
    }

    .sop-card {
        background: linear-gradient(145deg, #2d4a3e, #1e3a2f);
        border: 1px solid rgba(46, 213, 115, 0.3);
        border-radius: 10px;
        padding: 1rem;
        margin: 0.5rem 0;
        transition: transform 0.2s, box-shadow 0.2s;
    }

    .sop-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(46, 213, 115, 0.2);
    }

    /* Phase indicator */
    .phase-indicator {
        display: inline-flex;
        align-items: center;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.9rem;
        margin: 0.25rem;
    }

    .phase-active {
        background: linear-gradient(90deg, #00b894, #00cec9);
        color: white;
        animation: pulse 2s infinite;
    }

    .phase-complete {
        background: linear-gradient(90deg, #6c5ce7, #a29bfe);
        color: white;
    }

    .phase-pending {
        background: rgba(255,255,255,0.1);
        color: rgba(255,255,255,0.5);
    }

    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.7; }
    }

    /* Response container */
    .response-container {
        background: linear-gradient(145deg, #1a1a2e, #16213e);
        border: 1px solid rgba(102, 126, 234, 0.3);
        border-radius: 16px;
        padding: 2rem;
        margin-top: 1rem;
        box-shadow: 0 8px 32px rgba(0,0,0,0.3);
    }

    /* Verdict badges */
    .verdict-compliant {
        background: linear-gradient(90deg, #00b894, #55efc4);
        color: #1a1a2e;
        padding: 0.5rem 1.5rem;
        border-radius: 25px;
        font-weight: 700;
        display: inline-block;
    }

    .verdict-non-compliant {
        background: linear-gradient(90deg, #e74c3c, #ff7675);
        color: white;
        padding: 0.5rem 1.5rem;
        border-radius: 25px;
        font-weight: 700;
        display: inline-block;
    }

    /* Sidebar styling */
    .css-1d391kg {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
    }

    /* Button styling */
    .stButton > button {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        padding: 0.75rem 2rem;
        border-radius: 25px;
        font-weight: 600;
        font-size: 1rem;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
    }

    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.6);
    }

    /* Text input styling */
    .stTextArea textarea {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.2);
        border-radius: 12px;
        color: white;
        font-size: 1rem;
    }

    .stTextArea textarea:focus {
        border-color: #667eea;
        box-shadow: 0 0 0 2px rgba(102, 126, 234, 0.3);
    }

    /* Metrics styling */
    .metric-container {
        background: rgba(255,255,255,0.05);
        border-radius: 10px;
        padding: 1rem;
        text-align: center;
    }

    .metric-value {
        font-size: 2rem;
        font-weight: 700;
        background: linear-gradient(90deg, #667eea, #764ba2);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    .metric-label {
        color: rgba(255,255,255,0.7);
        font-size: 0.9rem;
    }

    /* Download button */
    .download-btn {
        background: linear-gradient(90deg, #00b894, #00cec9);
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 8px;
        text-decoration: none;
        display: inline-block;
        margin: 0.25rem;
        font-size: 0.85rem;
    }

    /* Spinner */
    .loading-spinner {
        display: flex;
        justify-content: center;
        align-items: center;
        padding: 2rem;
    }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Expander styling */
    .streamlit-expanderHeader {
        background: rgba(255,255,255,0.05);
        border-radius: 8px;
    }
</style>
""",
    unsafe_allow_html=True,
)


# ============================================================================
# INITIALIZE SESSION STATE
# ============================================================================
if 'agent' not in st.session_state:
    st.session_state.agent = None
if 'messages' not in st.session_state:
    st.session_state.messages = []
if "phase" not in st.session_state:
    st.session_state.phase = "IDLE"
if "confirmed_sops" not in st.session_state:
    st.session_state.confirmed_sops = []
if 'phase1_output' not in st.session_state:
    st.session_state.phase1_output = {}
if 'phase2_output' not in st.session_state:
    st.session_state.phase2_output = {}
if 'processing' not in st.session_state:
    st.session_state.processing = False
if 'downloaded_files' not in st.session_state:
    st.session_state.downloaded_files = []

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================
@st.cache_resource
def initialize_agent():
    """Initialize the Bedrock CCO Agent"""
    try:
        skills_dir = Path(__file__).parent / 'skills'
        agent = BedrockCCOAgent(
            skills_dir=str(skills_dir),
            model_id=os.getenv('BEDROCK_MODEL_ID'),
            region=os.getenv('AWS_REGION', 'us-east-1'),
            sop_library_path='sop_library.csv',
        )
        return agent
    except Exception as e:
        st.error(f"Failed to initialize agent: {str(e)}")
        return None

def get_downloaded_sops():
    """Get list of downloaded SOP files"""
    data_dir = Path(__file__).parent / 'data'
    if data_dir.exists():
        return list(data_dir.glob('*.pdf')) + list(data_dir.glob('*.txt'))
    return []

def cleanup_sop_cache(confirmed_sops: list) -> dict:
    """
    Clean up SOP cache to only keep files matching confirmed SOPs.
    Deletes any SOPs not in the confirmed list.

    Returns:
        dict with 'kept', 'deleted', and 'to_download' lists
    """
    data_dir = Path(__file__).parent / 'data'
    if not data_dir.exists():
        data_dir.mkdir(parents=True, exist_ok=True)
        return {'kept': [], 'deleted': [], 'to_download': confirmed_sops}

    kept = []
    deleted = []

    # Get all existing SOP files
    existing_files = list(data_dir.glob('*.pdf')) + list(data_dir.glob('*.txt'))

    for file_path in existing_files:
        file_name = file_path.stem.upper()  # Get filename without extension

        # Check if this file matches any confirmed SOP
        file_matches_confirmed = False
        for sop_id in confirmed_sops:
            sop_id_upper = sop_id.upper()
            # Check if SOP ID is in filename (e.g., "SOP-WH-003" in "SOP-WH-003_v1.pdf")
            if sop_id_upper in file_name or sop_id_upper.replace('-', '') in file_name.replace(
                '-', ''
            ):
                file_matches_confirmed = True
                kept.append(file_path.name)
                break

        # Delete non-matching files
        if not file_matches_confirmed:
            try:
                file_path.unlink()
                deleted.append(file_path.name)
            except Exception as e:
                st.warning(f"Could not delete {file_path.name}: {e}")

    # Determine which SOPs still need to be downloaded
    to_download = []
    for sop_id in confirmed_sops:
        sop_found = False
        for kept_file in kept:
            if sop_id.upper() in kept_file.upper() or sop_id.upper().replace(
                '-', ''
            ) in kept_file.upper().replace('-', ''):
                sop_found = True
                break
        if not sop_found:
            to_download.append(sop_id)

    return {'kept': kept, 'deleted': deleted, 'to_download': to_download}

def render_phase_indicator(current_phase):
    """Render phase progress indicator"""
    phases = [
        ("1️⃣", "Parse", "PHASE_1"),
        ("2️⃣", "Triage", "PHASE_2"),
        ("✅", "Confirm", "CONFIRM"),
        ("3️⃣", "Execute", "PHASE_3"),
        ("📧", "Email", "PHASE_4"),
    ]

    phase_order = [
        "IDLE",
        "PHASE_1",
        "PHASE_2",
        "CONFIRM",
        WAITING_FOR_CONFIRM,
        "PHASE_3",
        "PHASE_4",
        "COMPLETE",
    ]
    current_index = phase_order.index(current_phase) if current_phase in phase_order else 0

    cols = st.columns(len(phases))
    for i, (icon, name, phase) in enumerate(phases):
        phase_index = phase_order.index(phase) if phase in phase_order else i + 1
        with cols[i]:
            if phase_index < current_index:
                st.markdown(
                    f"""
                    <div class="phase-indicator phase-complete">
                        {icon} {name}
                    </div>
                """,
                    unsafe_allow_html=True,
                )
            elif phase_index == current_index or (
                current_phase == WAITING_FOR_CONFIRM and name == "Confirm"
            ):
                st.markdown(
                    f"""
                    <div class="phase-indicator phase-active">
                        {icon} {name}
                    </div>
                """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"""
                    <div class="phase-indicator phase-pending">
                        {icon} {name}
                    </div>
                """,
                    unsafe_allow_html=True,
                )


# ============================================================================
# SIDEBAR
# ============================================================================
with st.sidebar:
    st.markdown("### 🏥 CCO Agent")
    st.markdown("---")

    # Agent Status
    agent = initialize_agent()
    if agent:
        st.success("✅ Agent Connected")
        st.session_state.agent = agent

        # Show discovered skills
        with st.expander("🔧 Available Skills", expanded=False):
            for skill_name in agent.skills.keys():
                st.markdown(f"• {skill_name}")
    else:
        st.error("❌ Agent Not Connected")

    st.markdown("---")

    # Quick Actions
    st.markdown("### ⚡ Quick Actions")

    if st.button("🔄 Reset Session", use_container_width=True):
        st.session_state.messages = []
        st.session_state.phase = "IDLE"
        st.session_state.confirmed_sops = []
        st.session_state.phase1_output = {}
        st.session_state.phase2_output = {}
        st.session_state.processing = False
        st.rerun()

    if st.button("🗑️ Clear Downloaded SOPs", use_container_width=True):
        data_dir = Path(__file__).parent / 'data'
        if data_dir.exists():
            for f in data_dir.glob('*'):
                if f.is_file():
                    f.unlink()
            st.success("Cleared!")
            st.rerun()

    st.markdown("---")

    # Downloaded Files
    st.markdown("### 📁 Downloaded SOPs")
    downloaded = get_downloaded_sops()
    if downloaded:
        for f in downloaded:
            st.markdown(f"📄 {f.name}")
    else:
        st.markdown("*No files downloaded yet*")

    st.markdown("---")

    # Example Queries
    st.markdown("### 💡 Example Queries")

    examples = [
        "How do I calibrate the analytical balance?",
        "We stored expired materials in the warehouse. Is this compliant?",
        "Audit temperature logging done every 4 hours and email to QA Manager",
    ]

    for example in examples:
        if st.button(example[:40] + "...", key=f"ex_{hash(example)}", use_container_width=True):
            st.session_state.current_query = example
            st.rerun()

# ============================================================================
# MAIN CONTENT
# ============================================================================

# Header
st.markdown(
    """
<div class="main-header">
    <h1>🏥 AI Chief Compliance Officer</h1>
    <p>Pharmaceutical SOP Compliance & Guidance System | Powered by AWS Bedrock</p>
</div>
""",
    unsafe_allow_html=True,
)


# Phase Progress Indicator
st.markdown("### 📊 Processing Pipeline")
render_phase_indicator(st.session_state.phase)

st.markdown("---")

# Main Query Interface
col1, col2 = st.columns([3, 1])

with col1:
    query = st.text_area(
        "Enter your compliance query:",
        value=st.session_state.get('current_query', ''),
        height=100,
        placeholder="e.g., 'How do I calibrate the analytical balance?' or 'We logged temperatures every 4 hours. Is this compliant?'",
        key="query_input",
    )

with col2:
    st.markdown("<br>", unsafe_allow_html=True)
    process_button = st.button("🚀 Process Query", use_container_width=True, type="primary")

    if st.session_state.phase == WAITING_FOR_CONFIRM:
        confirm_button = st.button("✅ Confirm & Execute", use_container_width=True)
    else:
        confirm_button = False

# ============================================================================
# PROCESSING LOGIC
# ============================================================================

if process_button and query and st.session_state.agent:
    st.session_state.phase = "PHASE_1"
    st.session_state.messages = []
    st.session_state.processing = True

    # Create a container for streaming output
    with st.container():
        st.markdown("### 🔄 Processing...")

        # Phase 1: Intent Parsing
        with st.status("🔵 Phase 1: Parsing Intent...", expanded=True) as status:
            st.write("Analyzing your query...")

            try:
                # Run Phase 1
                phase1_output = st.session_state.agent._run_phase_1(query)
                st.session_state.phase1_output = phase1_output

                st.write(f"✅ Intent: **{phase1_output.get('intent', 'Unknown')}**")
                st.write(f"📁 Domain: **{phase1_output.get('domain', 'Unknown')}**")
                st.write(f"🔍 Entities: {phase1_output.get('entities', [])}")

                if phase1_output.get("email_required"):
                    st.write(
                        f"📧 Email Required: Yes → {phase1_output.get('email_recipient', 'N/A')}"
                    )

                status.update(label="✅ Phase 1 Complete", state="complete")
                st.session_state.phase = "PHASE_2"

            except Exception as e:
                status.update(label="❌ Phase 1 Failed", state="error")
                st.error(f"Error: {str(e)}")
                st.session_state.processing = False

        # Phase 2: SOP Triage
        if st.session_state.phase == "PHASE_2":
            with st.status("🟢 Phase 2: Finding Relevant SOPs...", expanded=True) as status:
                st.write("Searching SOP library...")

                try:
                    phase2_output = st.session_state.agent._run_phase_2(
                        query, st.session_state.phase1_output
                    )
                    st.session_state.phase2_output = phase2_output
                    st.session_state.confirmed_sops = phase2_output.get("confirmed_sops", [])

                    # Display confirmed SOPs
                    st.write("**Identified SOPs:**")
                    for sop in st.session_state.confirmed_sops:
                        version = phase2_output.get('versions', {}).get(sop, '1.0')
                        st.markdown(
                            f"""
                        <div class="sop-card">
                            📋 <strong>{sop}</strong> (Version {version})
                        </div>
                        """,
                            unsafe_allow_html=True,
                        )

                    status.update(label="✅ Phase 2 Complete", state="complete")
                    st.session_state.phase = WAITING_FOR_CONFIRM

                    # Store state in agent
                    st.session_state.agent.session_state["phase"] = WAITING_FOR_CONFIRM
                    st.session_state.agent.session_state["intent"] = (
                        st.session_state.phase1_output.get("intent")
                    )
                    st.session_state.agent.session_state["confirmed_sops"] = (
                        st.session_state.confirmed_sops
                    )
                    st.session_state.agent.session_state["original_query"] = query
                    st.session_state.agent.session_state["email_required"] = (
                        st.session_state.phase1_output.get("email_required", False)
                    )
                    st.session_state.agent.session_state["email_recipient"] = (
                        st.session_state.phase1_output.get("email_recipient")
                    )

                except Exception as e:
                    status.update(label="❌ Phase 2 Failed", state="error")
                    st.error(f"Error: {str(e)}")

        st.session_state.processing = False
        st.rerun()

# ============================================================================
# CONFIRMATION & PHASE 3 EXECUTION
# ============================================================================

if st.session_state.phase == WAITING_FOR_CONFIRM:
    st.markdown("### 📋 Scope Confirmation Required")

    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown(
            """
        <div class="status-card">
            <h4>📊 Analysis Summary</h4>
        </div>
        """,
            unsafe_allow_html=True,
        )

        st.write(f"**Intent:** {st.session_state.phase1_output.get('intent', 'Unknown')}")
        st.write(f"**Domain:** {st.session_state.phase1_output.get('domain', 'Unknown')}")
        st.write(f"**Entities:** {', '.join(st.session_state.phase1_output.get('entities', []))}")

        if st.session_state.phase1_output.get("email_required"):
            st.info(
                f"📧 Email will be drafted for: {st.session_state.phase1_output.get('email_recipient', 'N/A')}"
            )

    with col2:
        st.markdown("**Confirmed SOPs:**")
        for sop in st.session_state.confirmed_sops:
            version = st.session_state.phase2_output.get('versions', {}).get(sop, '1.0')
            st.markdown(f"📄 **{sop}** v{version}")

    st.markdown("---")

    # Confirm button
    if st.button("✅ Confirm & Execute Analysis", type="primary", use_container_width=True):
        st.session_state.phase = "PHASE_3"

        with st.container():
            intent = st.session_state.phase1_output.get("intent", 'AUDIT')

            # Phase 3: Execute
            phase_label = (
                "🟡 Phase 3: Subject Matter Expert..."
                if intent == "INSTRUCTIONAL"
                else "🔴 Phase 3: Compliance Audit..."
            )

            with st.status(phase_label, expanded=True) as status:
                st.write("Fetching SOP content from Google Drive...")

                response_placeholder = st.empty()

                try:
                    # === CACHE CLEANUP: Delete non-matching SOPs ===
                    st.write("🗂️ Checking SOP cache...")
                    cache_result = cleanup_sop_cache(st.session_state.confirmed_sops)

                    if cache_result['deleted']:
                        st.write(
                            f"🗑️ Deleted non-matching files: {', '.join(cache_result['deleted'])}"
                        )
                    if cache_result['kept']:
                        st.write(f"✅ Keeping cached files: {', '.join(cache_result['kept'])}")
                    if cache_result['to_download']:
                        st.write(f"📥 SOPs to download: {', '.join(cache_result['to_download'])}")
                    else:
                        st.write("✅ All required SOPs already cached!")

                    st.write("---")
                    
                    # Show downloading status
                    download_status = st.empty()
                    download_status.info("📡 Agent is fetching SOPs from Google Drive and analyzing content... This may take a moment.")
                    
                    # Progress indicator
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    # Simulate progress while agent works
                    status_text.text("Step 1/4: Connecting to Google Drive...")
                    progress_bar.progress(10)
                    
                    # Run Phase 3 - Agent will download and analyze

                    status_text.text("Step 2/4: Downloading SOP documents...")
                    progress_bar.progress(30)
                    
                    if intent == "INSTRUCTIONAL":
                        final_response = st.session_state.agent._run_phase_3_sme(
                            query, st.session_state.phase1_output, st.session_state.phase2_output
                        )
                    else:
                        final_response = st.session_state.agent._run_phase_3_auditor(
                            query, st.session_state.phase1_output, st.session_state.phase2_output
                        )
                    
                    status_text.text("Step 3/4: Extracting and analyzing content...")
                    progress_bar.progress(80)
                    
                    # Show downloaded files
                    downloaded = get_downloaded_sops()
                    if downloaded:
                        st.write(f"✅ Downloaded {len(downloaded)} SOP file(s):")
                        for f in downloaded:
                            st.write(f"   📄 {f.name}")
                    
                    status_text.text("Step 4/4: Generating response...")
                    progress_bar.progress(100)
                    download_status.success("✅ SOP analysis complete!")

                    st.session_state.agent.session_state["compliance_result"] = final_response
                    status.update(label="✅ Phase 3 Complete", state="complete")

                    # Phase 4: Email (if required)
                    if st.session_state.phase1_output.get("email_required"):
                        st.session_state.phase = "PHASE_4"
                        with st.status(
                            "📧 Phase 4: Drafting Email...", expanded=True
                        ) as email_status:
                            email_response = st.session_state.agent._run_phase_4_email(
                                query, st.session_state.phase1_output, final_response
                            )
                            final_response += (
                                f"\n\n{'='*50}\n📧 **EMAIL DRAFT**\n{'='*50}\n{email_response}"
                            )
                            email_status.update(label="✅ Phase 4 Complete", state="complete")

                    # Store final response
                    st.session_state.final_response = final_response
                    st.session_state.phase = "COMPLETE"

                except Exception as e:
                    status.update(label="❌ Execution Failed", state="error")
                    st.error(f"Error: {str(e)}")
                    st.session_state.phase = WAITING_FOR_CONFIRM

        st.rerun()

# ============================================================================
# DISPLAY FINAL RESPONSE
# ============================================================================

if st.session_state.phase == "COMPLETE" and hasattr(st.session_state, 'final_response'):
    st.markdown("### 📋 Compliance Analysis Result")

    # Check for verdict
    response = st.session_state.final_response

    if "NON-COMPLIANT" in response.upper():
        st.markdown(
            '<div class="verdict-non-compliant">⚠️ NON-COMPLIANT</div>', unsafe_allow_html=True
        )
    elif "COMPLIANT" in response.upper() and "NON-COMPLIANT" not in response.upper():
        st.markdown('<div class="verdict-compliant">✅ COMPLIANT</div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Response container
    st.markdown(
        """
    <div class="response-container">
    """,
        unsafe_allow_html=True,
    )

    st.markdown(response)

    st.markdown("</div>", unsafe_allow_html=True)

    # Downloaded files section
    st.markdown("---")
    st.markdown("### 📥 Downloaded SOP Documents")

    downloaded = get_downloaded_sops()
    if downloaded:
        cols = st.columns(min(len(downloaded), 4))
        for i, f in enumerate(downloaded):
            with cols[i % 4]:
                with open(f, 'rb') as file:
                    st.download_button(
                        label=f"📄 {f.name}",
                        data=file.read(),
                        file_name=f.name,
                        mime="application/pdf" if f.suffix == '.pdf' else "text/plain",
                        use_container_width=True,
                    )
    else:
        st.info("No SOP files were downloaded during this session.")

    # Metrics
    st.markdown("---")
    st.markdown("### 📊 Session Metrics")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Intent", st.session_state.phase1_output.get("intent", 'N/A'))

    with col2:
        st.metric("SOPs Analyzed", len(st.session_state.confirmed_sops))

    with col3:
        st.metric("Domain", st.session_state.phase1_output.get('domain', 'N/A')[:15])

    with col4:
        email_req = "Yes" if st.session_state.phase1_output.get("email_required") else "No"
        st.metric("Email Draft", email_req)

    # New Query Button
    st.markdown("---")
    if st.button("🔄 Start New Query", use_container_width=True):
        st.session_state.phase = "IDLE"
        st.session_state.messages = []
        st.session_state.confirmed_sops = []
        st.session_state.phase1_output = {}
        st.session_state.phase2_output = {}
        if hasattr(st.session_state, 'final_response'):
            del st.session_state.final_response
        if hasattr(st.session_state, 'current_query'):
            del st.session_state.current_query
        st.rerun()

# ============================================================================
# FOOTER
# ============================================================================
st.markdown("---")
st.markdown(
    """
<div style="text-align: center; color: rgba(255,255,255,0.5); padding: 1rem;">
    <p>🏥 AI Chief Compliance Officer | Pharmaceutical SOP Compliance System</p>
    <p style="font-size: 0.8rem;">Powered by AWS Bedrock & Google Drive MCP</p>
</div>
""",
    unsafe_allow_html=True,
)