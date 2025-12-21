# Logging Documentation

## 📋 What's Being Logged

All agent activity is logged to both:
- **Console** (stdout) - Real-time output with emojis and formatting
- **Log File** (`logs/agent.log`) - Persistent log file for analysis

## 📁 Log File Location

```
logs/agent.log
```

Logs are appended to the file (not overwritten), so you can track multiple sessions.

## 📊 What Gets Logged

### 1. Agent Initialization
- Skills discovered
- OneDrive MCP status
- Tool configuration

### 2. Query Processing
- User query
- Timestamp
- System prompt building
- Tool setup

### 3. Bedrock API Calls
- **Input tokens** (per call)
- **Output tokens** (per call)
- **Total tokens** (per call)
- Stop reason
- Model ID

### 4. Tool Execution
- Tool name and ID
- Tool input parameters
- Execution status (success/error)
- Result preview

### 5. Final Response
- Total token usage (cumulative)
- Response length
- Response preview

### 6. Errors
- Full traceback
- Error messages
- Context information

## 🔍 Example Log Entry

```
2025-12-20 22:23:35 | INFO | ======================================================================
2025-12-20 22:23:35 | INFO | STARTING QUERY PROCESSING
2025-12-20 22:23:35 | INFO | User Query: How do I calibrate the analytical balance?
2025-12-20 22:23:35 | INFO | Timestamp: 2025-12-20 22:23:35
2025-12-20 22:23:36 | INFO | Bedrock Response - Input: 1809, Output: 151, Total: 1960
2025-12-20 22:23:36 | INFO | Stop Reason: tool_use
2025-12-20 22:23:36 | INFO | Tool Call 1/1: list_directory (ID: toolu_bdrk_012UrChkP1Ff4yzSwUqKyeBz)
2025-12-20 22:23:36 | INFO | Tool Input: {"directory_path": "skills"}
2025-12-20 22:23:36 | INFO | Tool list_directory executed successfully
2025-12-20 22:23:40 | INFO | ======================================================================
2025-12-20 22:23:40 | INFO | FINAL RESPONSE RECEIVED
2025-12-20 22:23:40 | INFO | Total Input Tokens: 61372
2025-12-20 22:23:40 | INFO | Total Output Tokens: 3353
2025-12-20 22:23:40 | INFO | Grand Total: 64725
```

## 🐛 Troubleshooting with Logs

### Check Token Usage
```bash
grep "Total Tokens" logs/agent.log
```

### Find Errors
```bash
grep "ERROR" logs/agent.log
```

### Track Tool Calls
```bash
grep "Tool Call" logs/agent.log
```

### See All Bedrock Calls
```bash
grep "Bedrock Response" logs/agent.log
```

## 📈 Token Tracking

The logs show:
- **Per-iteration tokens** - See which iterations use most tokens
- **Cumulative totals** - Track total cost per query
- **Input vs Output** - Understand token distribution

## 🔧 Log Configuration

Logging is configured in `cco_agent/agent.py`:
- **Level**: INFO (logs INFO, WARNING, ERROR)
- **Format**: `Timestamp | Level | Message`
- **Location**: `logs/agent.log`
- **Mode**: Append (keeps history)

## 💡 Tips

1. **Monitor token usage** - Check logs to optimize queries
2. **Debug errors** - Full tracebacks in logs
3. **Track tool usage** - See which tools are used most
4. **Performance analysis** - Compare token usage across queries

---

**Logs are automatically created** - just run the agent and check `logs/agent.log`!


