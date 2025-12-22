def _run_command(self, command: str) -> str:
    """Execute shell command"""
    logger.info('Executing command: {}', command)

    try:
        # Security check: Limit what commands can be run if needed
        # For now, we trust the agent as it's running locally

        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(Path(self.skills_dir).parent),
        )

        output = f"Exit Code: {result.returncode}\n"
        if result.stdout:
            output += f"STDOUT:\n{result.stdout}\n"
        if result.stderr:
            output += f"STDERR:\n{result.stderr}\n"

        logger.info('Command output length: {}', len(output))
        return output

    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 60 seconds"
    except Exception as e:
        return f"Error executing command: {str(e)}"