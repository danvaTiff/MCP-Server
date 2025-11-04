# Brimag MCP Server

A Model Context Protocol (MCP) server that provides tools for interacting with the Brimag technician scheduling API.

## Overview

This MCP server exposes the Brimag API functionality as MCP tools that can be used by AI assistants and other MCP clients.

## Features

- List and search appointments
- Get appointment details
- List technicians and their specializations  
- Check technician availability
- Search by various criteria (date, status, technician, etc.)

## Setup

1. Navigate to the mcp-server directory:
   ```bash
   cd mcp-server
   ```

2. Create and activate a virtual environment:
   ```bash
   python3.11 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

Copy the example configuration and modify as needed:

```bash
cp config.example.json config.json
```

Edit `config.json` to point to your Brimag API endpoint:

```json
{
  "api_base_url": "http://localhost:8000",
  "api_key": "your-api-key-here"
}
```

## Running the MCP Server

```bash
python http_server.py
```

## MCP Tools

The server provides the following MCP tools:

### `list_appointments`
List appointments with optional filtering by technician, date range, or status.

### `get_appointment`
Get detailed information about a specific appointment.

### `list_technicians` 
List all available technicians with their specializations.

### `get_technician`
Get detailed information about a specific technician.

### `check_availability`
Check a technician's availability for a given date range.

### `search_appointments`
Search appointments by various criteria.

## Integration

To use this MCP server with an AI assistant, add it to your MCP configuration:

```json
{
  "mcpServers": {
    "brimag": {
      "command": "python",
      "args": ["/path/to/mcp-server/server.py"],
      "env": {}
    }
  }
}
```

## Development

For development with auto-reload:

```bash
python -m mcp_server --dev
```