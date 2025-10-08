"""
MCP Server Discovery and Proxy System
Updated for MCP Streamable HTTP protocol (2025-03-26)
This system discovers MCP servers on the local network and proxies tool calls
"""

import asyncio
import json
import socket
import aiohttp
from fastapi import FastAPI, WebSocket, HTTPException, WebSocketDisconnect, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Optional, Set, Any
import httpx
from concurrent.futures import ThreadPoolExecutor
import ipaddress
import uuid
from dotenv import load_dotenv
import os

load_dotenv()

app = FastAPI(title="MCP Discovery Hub")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Models
class MCPTool(BaseModel):
    name: str
    description: str
    inputSchema: Dict[str, Any]

class MCPServer(BaseModel):
    id: str
    name: str
    host: str
    port: int
    endpoint: str
    status: str
    tools: List[MCPTool]
    protocol_version: Optional[str] = None
    session_id: Optional[str] = None

class ToolExecutionRequest(BaseModel):
    server_id: str
    tool_name: str
    arguments: Dict

class LLMRequest(BaseModel):
    provider: str  # ollama, vllm, openai, claude, gemini
    endpoint: str
    model: str
    messages: List[Dict]
    selected_tools: List[Dict]

class ScanRequest(BaseModel):
    ports: Optional[List[int]] = None    

class ChatMessage(BaseModel):
    message: str
    provider: str
    endpoint: str
    model: str
    selected_tools: List[Dict]

# Storage
discovered_servers: Dict[str, MCPServer] = {}
active_websockets: Set[WebSocket] = set()
server_sessions: Dict[str, str] = {}  # server_id -> session_id

# Network Discovery Functions
def get_local_ip():
    """Get the local IP address"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def get_network_range():
    """Get the network range for scanning"""
    local_ip = get_local_ip()
    
    # Assume /24 network
    # network = '.'.join(local_ip.split('.')[:-1]) + '.0/24'
    # print(f"Local IP: {local_ip}, Network: {network}")
    
    # For simplicity, scan only the local IP
    network = local_ip + '/32'
    print(f"Local IP: {local_ip}, Network: {network}")    
    return network
    

async def initialize_mcp_session(host: str, port: int, endpoint: str = "/mcp") -> Optional[tuple[Dict, str]]:
    """Initialize a session with an MCP server"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # Send initialize request
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "clientInfo": {
                        "name": "MCP Discovery Hub",
                        "version": "1.0.0"
                    },
                    "capabilities": {}
                }
            }
            
            response = await client.post(
                f"http://{host}:{port}{endpoint}",
                json=init_request,
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json"
                }
            )
            
            if response.status_code == 200:
                session_id = response.headers.get("Mcp-Session-Id")
                data = response.json()
                
                if data.get("jsonrpc") == "2.0" and "result" in data:
                    return data["result"], session_id
    except Exception as e:
        print(f"Failed to initialize {host}:{port}{endpoint}: {e}")
    return None

async def get_mcp_tools(host: str, port: int, endpoint: str, session_id: str) -> Optional[List[Dict]]:
    """Get tools from an MCP server"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            tools_request = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {}
            }
            
            response = await client.post(
                f"http://{host}:{port}{endpoint}",
                json=tools_request,
                headers={
                    "Accept": "application/json",
                    "Mcp-Session-Id": session_id
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("jsonrpc") == "2.0" and "result" in data:
                    return data["result"].get("tools", [])
    except Exception as e:
        print(f"Failed to get tools from {host}:{port}: {e}")
    return None

async def probe_mcp_server(host: str, port: int) -> Optional[MCPServer]:
    """Probe a host:port combination to see if it's an MCP server"""
    # Try common MCP endpoints
    endpoints = ["/mcp", "/", "/v1/mcp"]
    
    for endpoint in endpoints:
        result = await initialize_mcp_session(host, port, endpoint)
        if result:
            server_info, session_id = result
            
            # Get tools list
            tools = await get_mcp_tools(host, port, endpoint, session_id)
            if tools is None:
                continue
            
            server = MCPServer(
                id=f"{host}:{port}",
                name=server_info.get("serverInfo", {}).get("name", f"MCP Server @ {host}"),
                host=host,
                port=port,
                endpoint=endpoint,
                status="online",
                protocol_version=server_info.get("protocolVersion"),
                session_id=session_id,
                tools=[
                    MCPTool(
                        name=tool["name"],
                        description=tool.get("description", ""),
                        inputSchema=tool.get("inputSchema", {})
                    )
                    for tool in tools
                ]
            )
            
            # Store session ID
            server_sessions[server.id] = session_id
            
            return server
    
    return None

async def scan_host(ip: str, ports: List[int]) -> List[MCPServer]:
    """Scan a single host for MCP servers on specified ports"""
    servers = []
    for port in ports:
        server = await probe_mcp_server(ip, port)
        if server:
            servers.append(server)
    return servers

async def broadcast_server_update(server: MCPServer):
    """Broadcast server discovery to all connected websockets"""
    message = {
        "type": "server_discovered",
        "server": server.dict()
    }
    disconnected = set()
    for ws in active_websockets:
        try:
            await ws.send_json(message)
        except Exception:
            disconnected.add(ws)
    
    # Remove disconnected websockets
    active_websockets.difference_update(disconnected)

async def discover_mcp_servers_streaming(ports: List[int] = [3000, 3001, 3002, 8080, 9000]):
    """Discover all MCP servers on the local network with streaming updates"""
    network = get_network_range()
    print(f"Scanning network: {network}")
    
    tasks = []
    
    # Scan all IPs in the network
    for ip in ipaddress.IPv4Network(network, strict=False):
        ip_str = str(ip)
        tasks.append((ip_str, ports))
    
    # Execute scans concurrently (in batches)
    batch_size = 20
    for i in range(0, len(tasks), batch_size):
        batch = tasks[i:i+batch_size]
        batch_tasks = [scan_host(ip, ports) for ip, ports in batch]
        results = await asyncio.gather(*batch_tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, list):
                for server in result:
                    # Store server
                    discovered_servers[server.id] = server
                    # Broadcast to all connected clients
                    await broadcast_server_update(server)

async def ensure_session(server: MCPServer) -> str:
    """Ensure we have a valid session with the server"""
    # Check if we have a session
    if server.id in server_sessions and server_sessions[server.id]:
        return server_sessions[server.id]
    
    # Initialize new session
    result = await initialize_mcp_session(server.host, server.port, server.endpoint)
    if result:
        _, session_id = result
        server_sessions[server.id] = session_id
        server.session_id = session_id
        return session_id
    
    raise HTTPException(status_code=500, detail="Failed to establish session with MCP server")

# API Endpoints
@app.post("/scan", response_model=List[MCPServer])
async def scan_network(request: ScanRequest):
    """Scan the local network for MCP servers"""
    ports = request.ports if request.ports else [3000, 3001, 3002, 8080, 9000]
    
    # Clear existing servers
    global discovered_servers, server_sessions
    discovered_servers = {}
    server_sessions = {}
    
    # Start streaming scan
    asyncio.create_task(discover_mcp_servers_streaming(ports))
    
    return []

@app.get("/servers", response_model=List[MCPServer])
async def get_servers():
    """Get all discovered MCP servers"""
    return list(discovered_servers.values())

@app.post("/execute-tool")
async def execute_tool(request: ToolExecutionRequest):
    """Execute a tool on a specific MCP server using MCP protocol"""
    
    print(f"Executing tool {request.tool_name} on server {request.server_id} with args {request.arguments}")
    server = discovered_servers.get(request.server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    
    try:
        # Ensure we have a valid session
        session_id = await ensure_session(server)
        
        # Create tool call request
        tool_request = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {
                "name": request.tool_name,
                "arguments": request.arguments
            }
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"http://{server.host}:{server.port}{server.endpoint}",
                json=tool_request,
                headers={
                    "Accept": "application/json",
                    "Mcp-Session-Id": session_id
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("jsonrpc") == "2.0":
                    if "result" in data:
                        return data["result"]
                    elif "error" in data:
                        raise HTTPException(
                            status_code=500,
                            detail=f"Tool execution error: {data['error'].get('message', 'Unknown error')}"
                        )
            
            raise HTTPException(status_code=response.status_code, detail="Failed to execute tool")
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat")
async def chat_with_tools(request: LLMRequest):
    """Send a chat request to the LLM with available tools"""
    
    # Format tools for the LLM
    tools_schema = []
    for tool_ref in request.selected_tools:
        server = discovered_servers.get(tool_ref["server_id"])
        if server:
            tool = next((t for t in server.tools if t.name == tool_ref["tool_name"]), None)
            if tool:
                tools_schema.append({
                    "name": f"{server.name}_{tool.name}",
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })
    
    # Call the appropriate LLM
    try:
        if request.provider == "ollama":
            return await chat_ollama(request, tools_schema)
        elif request.provider == "openai":
            return await chat_openai(request, tools_schema)
        elif request.provider == "claude":
            return await chat_claude(request, tools_schema)
        else:
            raise HTTPException(status_code=400, detail=f"Provider {request.provider} not supported")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

async def execute_tool_from_name(tool_name: str, tool_args: Dict, selected_tools: List[Dict]) -> Dict:
    """Execute a tool by its name (format: ServerName_toolname)"""
    # Parse the tool name to find server and tool
    for tool_ref in selected_tools:
        server = discovered_servers.get(tool_ref["server_id"])
        if not server:
            continue
            
        tool = next((t for t in server.tools if t.name == tool_ref["tool_name"]), None)
        if not tool:
            continue
            
        expected_name = f"{server.name}_{tool.name}".replace(" ", "_")
        if expected_name == tool_name:
            # Execute this tool
            try:
                result = await execute_tool(ToolExecutionRequest(
                    server_id=server.id,
                    tool_name=tool.name,
                    arguments=tool_args
                ))
                return result
            except Exception as e:
                return {"error": str(e)}
    
    return {"error": f"Tool {tool_name} not found"}

async def chat_ollama(request: LLMRequest, tools: List[Dict]):
    """Chat with Ollama - handles tool calling loop"""
    messages = request.messages.copy()
    
    # Add system prompt about tool usage
    if not messages or messages[0].get("role") != "system":
        messages.insert(0, {
            "role": "system",
            "content": "You are a helpful assistant with access to tools. When you need information or to perform actions, use the available tools. Always use tools when they can help answer the user's question."
        })
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        # Tool calling loop
        max_iterations = 5
        for iteration in range(max_iterations):
            response = await client.post(
                f"{request.endpoint}/api/chat",
                json={
                    "model": request.model,
                    "messages": messages,
                    "tools": tools,
                    "stream": False
                }
            )
            
            result = response.json()
            assistant_message = result.get("message", {})
            messages.append(assistant_message)
            
            # Check if tool calls were made
            tool_calls = assistant_message.get("tool_calls")
            if not tool_calls:
                # No more tool calls, return final response
                return result
            
            # Execute each tool call
            for tool_call in tool_calls:
                tool_name = tool_call.get("function", {}).get("name")
                tool_args = tool_call.get("function", {}).get("arguments", {})
                
                # Find the corresponding server and tool
                tool_result = await execute_tool_from_name(tool_name, tool_args, request.selected_tools)
                
                # Add tool result to messages
                messages.append({
                    "role": "tool",
                    "content": json.dumps(tool_result)
                })
        
        # If we hit max iterations, return last response
        return {"message": {"role": "assistant", "content": "Max tool iterations reached"}}

async def chat_openai(request: LLMRequest, tools: List[Dict]):
    """Chat with OpenAI - handles tool calling loop"""
    messages = request.messages.copy()
    
    # Add system prompt about tool usage
    if not messages or messages[0].get("role") != "system":
        messages.insert(0, {
            "role": "system",
            "content": "You are a helpful assistant with access to tools. When you need information or to perform actions, use the available tools. Always use tools when they can help answer the user's question."
        })
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        headers = {"Authorization": f"Bearer {request.endpoint}"}
        
        # Tool calling loop
        max_iterations = 5
        for iteration in range(max_iterations):
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json={
                    "model": request.model,
                    "messages": messages,
                    "tools": [{"type": "function", "function": t} for t in tools]
                }
            )
            
            result = response.json()
            assistant_message = result["choices"][0]["message"]
            messages.append(assistant_message)
            
            # Check if tool calls were made
            tool_calls = assistant_message.get("tool_calls")
            if not tool_calls:
                # No more tool calls, return final response
                return result
            
            # Execute each tool call
            for tool_call in tool_calls:
                tool_name = tool_call["function"]["name"]
                tool_args = json.loads(tool_call["function"]["arguments"])
                
                # Execute the tool
                tool_result = await execute_tool_from_name(tool_name, tool_args, request.selected_tools)
                
                # Add tool result to messages
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": json.dumps(tool_result)
                })
        
        # If we hit max iterations, return last response
        return {"choices": [{"message": {"role": "assistant", "content": "Max tool iterations reached"}}]}

async def chat_claude(request: LLMRequest, tools: List[Dict]):
    """Chat with Claude - handles tool calling loop"""
    messages = request.messages.copy()
    
    # Claude requires system prompt as a separate parameter, not in messages
    system_prompt = "You are a helpful assistant with access to tools. When you need information or to perform actions, use the available tools. Always use tools when they can help answer the user's question."
    
    # Remove system message from messages if present (Claude handles it separately)
    if messages and messages[0].get("role") == "system":
        system_prompt = messages[0]["content"]
        messages = messages[1:]
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        headers = {
            "x-api-key": request.endpoint,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        # Tool calling loop
        max_iterations = 5
        for iteration in range(max_iterations):
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json={
                    "model": request.model,
                    "system": system_prompt,
                    "messages": messages,
                    "tools": tools,
                    "max_tokens": 4096
                }
            )
            
            result = response.json()
            assistant_message = {
                "role": "assistant",
                "content": result.get("content", [])
            }
            messages.append(assistant_message)
            
            # Check if tool calls were made
            tool_uses = [block for block in result.get("content", []) if block.get("type") == "tool_use"]
            if not tool_uses:
                # No more tool calls, return final response
                return result
            
            # Execute each tool call
            tool_results = []
            for tool_use in tool_uses:
                tool_name = tool_use["name"]
                tool_args = tool_use["input"]
                
                # Execute the tool
                tool_result = await execute_tool_from_name(tool_name, tool_args, request.selected_tools)
                
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_use["id"],
                    "content": json.dumps(tool_result)
                })
            
            # Add tool results to messages
            messages.append({
                "role": "user",
                "content": tool_results
            })
        
        # If we hit max iterations, return last response
        return {"content": [{"type": "text", "text": "Max tool iterations reached"}]}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await websocket.accept()
    active_websockets.add(websocket)
    
    try:
        # Send current servers
        await websocket.send_json({
            "type": "initial_servers",
            "servers": [s.dict() for s in discovered_servers.values()]
        })
        
        while True:
            # Keep connection alive and handle incoming messages
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "scan":
                ports = message.get("ports", [3000, 3001, 3002, 8080, 9000])
                discovered_servers.clear()
                server_sessions.clear()
                asyncio.create_task(discover_mcp_servers_streaming(ports))
                await websocket.send_json({"type": "scan_started"})
            
            elif message.get("type") == "chat":
                # Handle streaming chat
                chat_data = message.get("data")
                async for chunk in stream_chat(chat_data):
                    await websocket.send_json(chunk)
                    
    except WebSocketDisconnect:
        active_websockets.remove(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        if websocket in active_websockets:
            active_websockets.remove(websocket)

async def build_system_prompt(tools_schema):
    if not tools_schema:
        return "You are a helpful assistant."
    tools_desc = "\n".join(
        [f"- {tool['name']}: {tool['description']}" for tool in tools_schema]
    )
    return (
        "You are a helpful assistant connected to external tools via MCP.\n\n"
        f"TOOLS YOU CAN USE:\n{tools_desc}\n\n"
        "If the user request matches a tool, respond ONLY with JSON objects in the form:\n"
        '{"tool": "<tool_name>", "arguments": {"arg1": "value", ...}}\n'
        "You can return multiple tool calls in a list for multi-step tasks.\n"
        "Do not add extra text outside JSON unless it is plain explanation for the user."
    )

async def stream_chat(chat_data: Dict):
    """Stream chat responses with tool execution"""
    provider = chat_data.get("provider")
    endpoint = chat_data.get("endpoint")
    model = chat_data.get("model")
    messages = chat_data.get("messages", [])
    selected_tools = chat_data.get("selected_tools", [])
    
    # Add system prompt
    # if not messages or messages[0].get("role") != "system":
    #     messages.insert(0, {
    #         "role": "system",
    #         "content": "You are a helpful assistant with access to tools. When you need information or to perform actions, use the available tools. Always use tools when they can help answer the user's question."
    #     })
    
    # Format tools
    tools_schema = []
    for tool_ref in selected_tools:
        server = discovered_servers.get(tool_ref["server_id"])
        if server:
            tool = next((t for t in server.tools if t.name == tool_ref["tool_name"]), None)
            if tool:
                tools_schema.append({
                    "name": f"{server.name}_{tool.name}".replace(" ", "_"),
                    "description": tool.description,
                    "parameters": tool.inputSchema
                })
    
    if not messages or messages[0].get("role") != "system":
        system_prompt = await build_system_prompt(tools_schema)
        messages.insert(0, {"role": "system", "content": system_prompt})

    try:
        if provider == "ollama":
            async with httpx.AsyncClient(timeout=120.0) as client:
                # Tool calling loop
                max_iterations = 5
                for iteration in range(max_iterations):
                    async with client.stream(
                        "POST",
                        f"{endpoint}/api/chat",
                        json={
                            "model": model,
                            "messages": messages,
                            "tools": tools_schema,
                            "stream": False
                        }
                    ) as response:
                        full_content = ""
                        tool_calls = []

                        async for line in response.aiter_lines():
                            if line:
                                try:
                                    data = json.loads(line)
                                    message = data.get("message", {})
                                    content = message.get("content", "")
                                    
                                    if content:
                                        full_content += content
                                        yield {
                                            "type": "chat_chunk",
                                            "content": content,
                                            "done": False
                                        }
                                    
                                    # Check for tool calls
                                    if message.get("tool_calls"):
                                        tool_calls = message["tool_calls"]
                                    
                                    if data.get("done"):
                                        break
                                        
                                except json.JSONDecodeError:
                                    pass
                        
                        # If tool calls were made, execute them
                        if tool_calls:
                            messages.append({
                                "role": "assistant",
                                "content": full_content,
                                "tool_calls": tool_calls
                            })
                            
                            yield {
                                "type": "chat_chunk",
                                "content": "\n\n[Executing tools...]\n\n",
                                "done": False
                            }
                            
                            # Execute each tool
                            for tool_call in tool_calls:

                                # Extract tool name and arguments
                                tool_name = tool_call.get("function", {}).get("name")
                                tool_args = tool_call.get("function", {}).get("arguments", {})

                                print(f"Executing tool: {tool_name} with args: {tool_args}")
                                
                                tool_result = await execute_tool_from_name(tool_name, tool_args, selected_tools)
                                
                                messages.append({
                                    "role": "tool",
                                    "content": json.dumps(tool_result)
                                })
                            
                            # Continue to next iteration (tool calling loop)
                            continue
                        else:
                            # No tool calls, we're done
                            yield {
                                "type": "chat_chunk",
                                "content": "",
                                "done": True
                            }
                            return
                
                # Max iterations reached
                yield {
                    "type": "chat_chunk",
                    "content": "\n\n[Max tool iterations reached]",
                    "done": True
                }
        else:
            # For non-streaming providers, send single response
            yield {
                "type": "chat_chunk",
                "content": "Streaming not supported for this provider yet",
                "done": True
            }
    except Exception as e:
        yield {
            "type": "error",
            "error": str(e)
        }

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up sessions on shutdown"""
    for server_id, session_id in server_sessions.items():
        server = discovered_servers.get(server_id)
        if server:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.delete(
                        f"http://{server.host}:{server.port}{server.endpoint}",
                        headers={"Mcp-Session-Id": session_id}
                    )
            except Exception:
                pass

if __name__ == "__main__":
    import uvicorn
    print("Starting MCP Discovery Hub on port 8000...")
    print("WebSocket endpoint: ws://localhost:8000/ws")
    print("Scan endpoint: POST http://localhost:8000/scan")
    uvicorn.run(app, host="0.0.0.0", port=8000)