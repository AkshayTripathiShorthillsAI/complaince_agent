#!/usr/bin/env python3
"""
Main entry point for AWS Bedrock-powered Pharmaceutical Compliance Agent
Uses Anthropic Skills pattern with MCP tools and code execution
"""

import os
import sys
from cco_agent.agent import BedrockCCOAgent


def main():
    """Main entry point"""
    # Get paths
    current_dir = os.path.dirname(os.path.abspath(__file__))
    skills_dir = os.path.join(current_dir, 'skills')

    # Check if directories exist
    if not os.path.exists(skills_dir):
        print(f'❌ Error: Skills directory not found at {skills_dir}')
        sys.exit(1)

    # Check for AWS credentials
    if not (os.getenv('AWS_ACCESS_KEY_ID') or os.getenv('AWS_PROFILE')):
        print('❌ Error: AWS credentials not found.')
        print('Please set AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY or AWS_PROFILE in .env')
        print('\nExample .env entries:')
        print('AWS_ACCESS_KEY_ID=your_access_key')
        print('AWS_SECRET_ACCESS_KEY=your_secret_key')
        print('AWS_REGION=us-east-1')
        print('BEDROCK_MODEL_ID=arn:aws:bedrock:us-east-1:805540377185:inference-profile/us.anthropic.claude-sonnet-4-5-20250929-v1:0')
        sys.exit(1)

    # Initialize the Bedrock-powered CCO Agent
    try:
        agent = BedrockCCOAgent(
            skills_dir=skills_dir,
            model_id=os.getenv('BEDROCK_MODEL_ID'),
            region=os.getenv('AWS_REGION', 'us-east-1'),
            sop_library_path='sop_library.csv'
        )
    except Exception as e:
        print(f'❌ Error initializing agent: {e}')
        sys.exit(1)

    # Check command-line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == '--interactive' or sys.argv[1] == '-i':
            # Run in interactive mode
            agent.run_interactive()
        elif sys.argv[1] == '--help' or sys.argv[1] == '-h':
            print_help()
        else:
            # Process single query from command line
            query = ' '.join(sys.argv[1:])
            print('\n🤔 Processing query...\n')
            response = agent.process_query(query)
            print("\n" + "="*70)
            print("📋 FINAL RESPONSE")
            print("="*70)
            print(response)
            print("="*70)
    else:
        # Run example queries by default
        run_examples(agent)


def run_examples(agent: BedrockCCOAgent):
    """Run example queries"""
    print('\n' + '═' * 70)
    print('🧪 AWS BEDROCK PHARMACEUTICAL COMPLIANCE AGENT - EXAMPLES')
    print('═' * 70)
    print('\nRunning example queries to demonstrate capabilities...\n')

    examples = [
        {
            'name': 'Instructional Query',
            'query': 'How do I calibrate the analytical balance?',
            'description': 'Asking for procedural guidance'
        },
        {
            'name': 'Audit Query',
            'query': 'We logged temperatures every 3 hours instead of every 2. Is that compliant?',
            'description': 'Verifying compliance'
        }
    ]

    for i, example in enumerate(examples, 1):
        print(f'\n📌 Example {i}: {example["name"]}')
        print(f'Description: {example["description"]}')
        print(f'Query: "{example["query"]}"')
        print('\n' + '─' * 70)

        response = agent.process_query(example['query'])
        print("\n" + "="*70)
        print("📋 FINAL RESPONSE")
        print("="*70)
        print(response)
        print("="*70)

        if i < len(examples):
            print('\n' + '─' * 70)
            input('\nPress Enter to continue to next example...')

    print('\n\n✅ Examples completed!')
    print('\n💡 Tips:')
    print('  • Run with --interactive (-i) for interactive mode')
    print('  • Pass a query directly: python bedrock_main.py "your query here"')
    print('  • The agent can execute Python code to process SOP library data\n')


def print_help():
    """Print help information"""
    help_text = """
╔══════════════════════════════════════════════════════════════════════╗
║    AWS BEDROCK PHARMACEUTICAL COMPLIANCE AGENT (CCO) - HELP        ║
╚══════════════════════════════════════════════════════════════════════╝

USAGE:
    python bedrock_main.py [OPTIONS] [QUERY]

OPTIONS:
    -i, --interactive    Run in interactive mode
    -h, --help          Show this help message

EXAMPLES:
    # Run example queries (default)
    python bedrock_main.py

    # Interactive mode
    python bedrock_main.py --interactive

    # Single query
    python bedrock_main.py "How do I calibrate the balance?"

ABOUT:
    This agent uses AWS Bedrock to access Claude with:
    
    - Anthropic Skills pattern for autonomous skill selection
    - Code execution capability (Triage skill can write Python code)
    - OneDrive MCP integration (fetch SOPs from cloud storage)
    - Progressive disclosure (loads skills dynamically)

FEATURES:
    1. Query Intent Parser - Normalizes queries and classifies intent
    2. SOP Triage and Selection - Maps queries to SOPs (with code execution)
    3. Compliance Auditor - Evaluates actions against SOP requirements
    4. Subject Matter Expert - Provides instructional guidance from SOPs

SETUP:
    1. Install dependencies: pip install -r requirements.txt
    2. Set AWS credentials in .env:
       AWS_ACCESS_KEY_ID=your_key
       AWS_SECRET_ACCESS_KEY=your_secret
       AWS_REGION=us-east-1
       BEDROCK_MODEL_ID=arn:aws:bedrock:...
    3. Ensure SOP library files exist:
       - sop_library.csv (master index)
       - 13. List of all the SOPs/Version [1|2]/[SOP-Number].pdf
    4. Run: python main.py

For more information, see README.md
"""
    print(help_text)


if __name__ == '__main__':
    main()

