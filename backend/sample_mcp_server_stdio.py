"""
MCP Server Implementation (Protocol Compliant)
Follows the official Model Context Protocol specification using JSON-RPC 2.0
"""

import asyncio
import json
import sys
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
import os

@dataclass
class Tool:
    name: str
    description: str
    inputSchema: Dict[str, Any]

class MCPServer:
    def __init__(self, name: str, version: str):
        self.name = name
        self.version = version
        self.tools: List[Tool] = []
        self.request_id = 0
        
    def add_tool(self, tool: Tool):
        """Register a tool with the server"""
        self.tools.append(tool)
    
    async def handle_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle incoming JSON-RPC 2.0 messages"""
        jsonrpc = message.get("jsonrpc")
        if jsonrpc != "2.0":
            return self.error_response(None, -32600, "Invalid Request")
        
        method = message.get("method")
        params = message.get("params", {})
        msg_id = message.get("id")
        
        # Handle different MCP methods
        if method == "initialize":
            return await self.handle_initialize(msg_id, params)
        elif method == "tools/list":
            return await self.handle_tools_list(msg_id)
        elif method == "tools/call":
            return await self.handle_tools_call(msg_id, params)
        elif method == "ping":
            return self.success_response(msg_id, {})
        else:
            return self.error_response(msg_id, -32601, f"Method not found: {method}")
    
    async def handle_initialize(self, msg_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle initialize request"""
        return self.success_response(msg_id, {
            "protocolVersion": "2024-11-05",
            "serverInfo": {
                "name": self.name,
                "version": self.version
            },
            "capabilities": {
                "tools": {}
            }
        })
    
    async def handle_tools_list(self, msg_id: Any) -> Dict[str, Any]:
        """Handle tools/list request"""
        tools_list = [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.inputSchema
            }
            for tool in self.tools
        ]
        
        return self.success_response(msg_id, {
            "tools": tools_list
        })
    
    async def handle_tools_call(self, msg_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle tools/call request"""
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        # Find the tool
        tool_func = None
        if tool_name == "read_file":
            tool_func = self.read_file
        elif tool_name == "write_file":
            tool_func = self.write_file
        elif tool_name == "list_directory":
            tool_func = self.list_directory
        elif tool_name == "get_file_info":
            tool_func = self.get_file_info
        
        if not tool_func:
            return self.error_response(msg_id, -32602, f"Unknown tool: {tool_name}")
        
        try:
            result = await tool_func(arguments)
            return self.success_response(msg_id, {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result, indent=2)
                    }
                ]
            })
        except Exception as e:
            return self.error_response(msg_id, -32603, f"Tool execution error: {str(e)}")
    
    # Tool implementations
    async def read_file(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Read file contents"""
        path = args.get("path")
        if not path:
            raise ValueError("Missing 'path' argument")
        
        # Security: Prevent path traversal
        if ".." in path or path.startswith("/"):
            raise ValueError("Invalid path")
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "success": True,
                "path": path,
                "content": content,
                "size": len(content)
            }
        except FileNotFoundError:
            raise FileNotFoundError(f"File not found: {path}")
    
    async def write_file(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Write content to file"""
        path = args.get("path")
        content = args.get("content")
        
        if not path or content is None:
            raise ValueError("Missing 'path' or 'content' argument")
        
        # Security: Prevent path traversal
        if ".." in path or path.startswith("/"):
            raise ValueError("Invalid path")
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return {
            "success": True,
            "path": path,
            "bytes_written": len(content)
        }
    
    async def list_directory(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """List directory contents"""
        path = args.get("path", ".")
        
        # Security: Prevent path traversal
        if ".." in path:
            raise ValueError("Invalid path")
        
        entries = []
        for entry in os.listdir(path):
            full_path = os.path.join(path, entry)
            is_dir = os.path.isdir(full_path)
            entries.append({
                "name": entry,
                "type": "directory" if is_dir else "file",
                "path": full_path
            })
        
        return {
            "success": True,
            "path": path,
            "entries": entries,
            "count": len(entries)
        }
    
    async def get_file_info(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Get file information"""
        path = args.get("path")
        if not path:
            raise ValueError("Missing 'path' argument")
        
        # Security: Prevent path traversal
        if ".." in path or path.startswith("/"):
            raise ValueError("Invalid path")
        
        stat_info = os.stat(path)
        
        return {
            "success": True,
            "path": path,
            "size": stat_info.st_size,
            "modified": stat_info.st_mtime,
            "created": stat_info.st_ctime,
            "is_file": os.path.isfile(path),
            "is_directory": os.path.isdir(path)
        }
    
    def success_response(self, msg_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        """Create a successful JSON-RPC 2.0 response"""
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": result
        }
    
    def error_response(self, msg_id: Any, code: int, message: str) -> Dict[str, Any]:
        """Create an error JSON-RPC 2.0 response"""
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {
                "code": code,
                "message": message
            }
        }
    
    async def run(self):
        """Run the MCP server using stdio transport"""
        print("MCP File System Server started", file=sys.stderr)
        
        while True:
            try:
                # Read a line from stdin
                line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
                if not line:
                    break
                
                # Parse the JSON-RPC message
                try:
                    message = json.loads(line.strip())
                except json.JSONDecodeError as e:
                    response = self.error_response(None, -32700, f"Parse error: {str(e)}")
                    print(json.dumps(response), flush=True)
                    continue
                
                # Handle the message
                response = await self.handle_message(message)
                
                # Send the response
                print(json.dumps(response), flush=True)
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}", file=sys.stderr)
                break

def create_server() -> MCPServer:
    """Create and configure the MCP server"""
    server = MCPServer("File System MCP Server", "1.0.0")
    
    # Register tools
    server.add_tool(Tool(
        name="read_file",
        description="Read the contents of a file",
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to read"
                }
            },
            "required": ["path"]
        }
    ))
    
    server.add_tool(Tool(
        name="write_file",
        description="Write content to a file",
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to write"
                },
                "content": {
                    "type": "string",
                    "description": "Content to write to the file"
                }
            },
            "required": ["path", "content"]
        }
    ))
    
    server.add_tool(Tool(
        name="list_directory",
        description="List all files and directories in a given path",
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the directory to list",
                    "default": "."
                }
            }
        }
    ))
    
    server.add_tool(Tool(
        name="get_file_info",
        description="Get information about a file (size, modified time, etc.)",
        inputSchema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file"
                }
            },
            "required": ["path"]
        }
    ))
    
    return server

if __name__ == "__main__":
    server = create_server()
    asyncio.run(server.run())