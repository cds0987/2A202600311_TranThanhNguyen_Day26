$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
npx -y @modelcontextprotocol/inspector python .\mcp_server.py
