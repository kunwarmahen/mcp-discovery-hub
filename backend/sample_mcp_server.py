"""
MCP Server Implementation with Streamable HTTP Transport
Follows the official Model Context Protocol specification (2025-03-26) using JSON-RPC 2.0
Supports the new Streamable HTTP transport with SSE streaming
"""

from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any, Dict, List, Optional, AsyncGenerator
import json
import asyncio
from dataclasses import dataclass
import os
import uuid
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="MCP File System Server")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@dataclass
class Tool:
    name: str
    description: str
    inputSchema: Dict[str, Any]

# Configuration
REQUIRE_AUTH = os.getenv("MCP_REQUIRE_AUTH", "false").lower() == "true"
AUTH_TOKEN = os.getenv("MCP_AUTH_TOKEN", "")

def verify_auth(authorization: Optional[str] = None) -> bool:
    """Verify authorization token if enabled"""
    if not REQUIRE_AUTH:
        return True
    
    if not authorization:
        return False
    
    # Remove 'Bearer ' prefix if present
    token = authorization.replace("Bearer ", "").strip()
    
    return token == AUTH_TOKEN

class JSONRPCRequest(BaseModel):
    jsonrpc: str
    method: str
    params: Optional[Dict[str, Any]] = {}
    id: Optional[Any] = None

class MCPServer:
    def __init__(self, name: str, version: str):
        self.name = name
        self.version = version
        self.tools: List[Tool] = []
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.message_queues: Dict[str, asyncio.Queue] = {}
        
    def add_tool(self, tool: Tool):
        """Register a tool with the server"""
        self.tools.append(tool)
    
    async def handle_message(self, message: Dict[str, Any], session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Handle incoming JSON-RPC 2.0 messages"""
        jsonrpc = message.get("jsonrpc")
        if jsonrpc != "2.0":
            return self.error_response(None, -32600, "Invalid Request")
        
        method = message.get("method")
        params = message.get("params", {})
        msg_id = message.get("id")
        
        # Handle different MCP methods
        if method == "initialize":
            return await self.handle_initialize(msg_id, params, session_id)
        elif method == "tools/list":
            return await self.handle_tools_list(msg_id)
        elif method == "tools/call":
            return await self.handle_tools_call(msg_id, params)
        elif method == "ping":
            return self.success_response(msg_id, {})
        elif method == "notifications/initialized":
            # Client notification that initialization is complete
            return None
        else:
            return self.error_response(msg_id, -32601, f"Method not found: {method}")
    
    async def handle_initialize(self, msg_id: Any, params: Dict[str, Any], session_id: Optional[str]) -> Dict[str, Any]:
        """Handle initialize request"""
        # Create new session
        if not session_id:
            session_id = str(uuid.uuid4())
        
        self.sessions[session_id] = {
            "initialized": True,
            "client_info": params.get("clientInfo", {})
        }
        
        # Create message queue for this session
        self.message_queues[session_id] = asyncio.Queue()
        
        return self.success_response(msg_id, {
            "protocolVersion": "2024-11-05",
            "serverInfo": {
                "name": self.name,
                "version": self.version
            },
            "capabilities": {
                "tools": {}
            }
        }), session_id
    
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
        path = args.get("file_path")
        
        print(f"Reading file at path: {path}")
        
        if not path:
            raise ValueError("Missing 'file_path' argument")
        
        # Security: Prevent path traversal
        # if ".." in path or path.startswith("/"):
        #     raise ValueError("Invalid path")
        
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
    
    def cleanup_session(self, session_id: str):
        """Clean up session data"""
        if session_id in self.sessions:
            del self.sessions[session_id]
        if session_id in self.message_queues:
            del self.message_queues[session_id]

# Create the MCP server instance
mcp_server = MCPServer("File System MCP Server", "1.0.0")

# Register tools
mcp_server.add_tool(Tool(
    name="read_file",
    description="Read the contents of a file",
    inputSchema={
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to the file to read"
            }
        },
        "required": ["file_path"]
    }
))

mcp_server.add_tool(Tool(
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

mcp_server.add_tool(Tool(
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

mcp_server.add_tool(Tool(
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

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": mcp_server.name,
        "version": mcp_server.version,
        "protocol": "MCP Streamable HTTP",
        "endpoint": "/mcp"
    }

@app.post("/mcp")
@app.get("/mcp")
async def mcp_endpoint(
    request: Request,
    authorization: Optional[str] = Header(None),
    mcp_session_id: Optional[str] = Header(None, alias="Mcp-Session-Id")
):
    """
    Streamable HTTP endpoint - handles both POST and GET requests
    This is the main MCP endpoint following the 2025-03-26 specification
    """
    # Verify authorization
    if not verify_auth(authorization):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid or missing authorization token"
        )
    
    # Check Accept header to determine response type
    accept_header = request.headers.get("accept", "")
    wants_sse = "text/event-stream" in accept_header
    wants_json = "application/json" in accept_header
    
    # Handle GET request - return SSE stream if requested
    if request.method == "GET":
        if not wants_sse:
            raise HTTPException(
                status_code=405,
                detail="Method Not Allowed - GET requires text/event-stream Accept header"
            )
        
        # Validate session
        if not mcp_session_id or mcp_session_id not in mcp_server.sessions:
            raise HTTPException(status_code=400, detail="Invalid or missing Mcp-Session-Id")
        
        # Return SSE stream for this session
        async def sse_generator() -> AsyncGenerator[str, None]:
            queue = mcp_server.message_queues.get(mcp_session_id)
            if not queue:
                return
            
            try:
                while True:
                    if await request.is_disconnected():
                        break
                    
                    try:
                        message = await asyncio.wait_for(queue.get(), timeout=30.0)
                        yield f"data: {json.dumps(message)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                mcp_server.cleanup_session(mcp_session_id)
        
        return StreamingResponse(
            sse_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    
    # Handle POST request
    try:
        body = await request.json()
    except json.JSONDecodeError:
        error_response = mcp_server.error_response(None, -32700, "Parse error")
        return JSONResponse(content=error_response, status_code=400)
    
    # Check if this is an initialize request
    is_initialize = body.get("method") == "initialize"
    
    # For non-initialize requests, require session ID
    if not is_initialize:
        if not mcp_session_id or mcp_session_id not in mcp_server.sessions:
            raise HTTPException(status_code=400, detail="Invalid or missing Mcp-Session-Id")
    
    # Handle the message
    result = await mcp_server.handle_message(body, mcp_session_id)
    
    # For initialize, result is a tuple (response, session_id)
    if is_initialize and isinstance(result, tuple):
        response, new_session_id = result
        
        # Return based on Accept header
        if wants_sse and not wants_json:
            # Return SSE stream
            async def init_sse_generator() -> AsyncGenerator[str, None]:
                # Send the initialize response
                yield f"data: {json.dumps(response)}\n\n"
                
                # Continue streaming messages for this session
                queue = mcp_server.message_queues.get(new_session_id)
                if queue:
                    try:
                        while True:
                            if await request.is_disconnected():
                                break
                            
                            try:
                                message = await asyncio.wait_for(queue.get(), timeout=30.0)
                                yield f"data: {json.dumps(message)}\n\n"
                            except asyncio.TimeoutError:
                                yield ": keepalive\n\n"
                    finally:
                        mcp_server.cleanup_session(new_session_id)
            
            return StreamingResponse(
                init_sse_generator(),
                media_type="text/event-stream",
                headers={
                    "Mcp-Session-Id": new_session_id,
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no"
                }
            )
        else:
            # Return JSON
            return JSONResponse(
                content=response,
                headers={"Mcp-Session-Id": new_session_id}
            )
    
    # For other requests, return response (or None for notifications)
    if result is None:
        return JSONResponse(content={"status": "ok"})
    
    # Queue the response for SSE if session has a stream
    if mcp_session_id and mcp_session_id in mcp_server.message_queues:
        await mcp_server.message_queues[mcp_session_id].put(result)
    
    return JSONResponse(content=result)

@app.delete("/mcp")
async def mcp_delete(
    authorization: Optional[str] = Header(None),
    mcp_session_id: Optional[str] = Header(None, alias="Mcp-Session-Id")
):
    """Handle session termination"""
    if not verify_auth(authorization):
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    if mcp_session_id:
        mcp_server.cleanup_session(mcp_session_id)
    
    return JSONResponse(content={"status": "ok"})

if __name__ == "__main__":
    import uvicorn
    print("Starting MCP File System Server with Streamable HTTP transport on port 3000...")
    print("Endpoint: http://localhost:3000/mcp")
    print("\nAuthorization:")
    if REQUIRE_AUTH:
        print(f"  - Auth enabled: Token required")
        print(f"  - Set MCP_AUTH_TOKEN in .env file")
    else:
        print(f"  - Auth disabled: No token required")
        print(f"  - Set MCP_REQUIRE_AUTH=true in .env to enable")
    uvicorn.run(app, host="0.0.0.0", port=3000)