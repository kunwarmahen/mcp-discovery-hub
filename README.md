# 🔍 MCP Discovery Hub

> **Discover, connect, and interact with Model Context Protocol (MCP) servers across your local network - all from one beautiful interface.**

**Built on the principles of DLNA and UPnP - automatic device discovery for the AI era.**

<div align="center">

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![React 18](https://img.shields.io/badge/react-18-61dafb.svg)](https://reactjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688.svg)](https://fastapi.tiangolo.com/)

[Features](#-features) • [Quick Start](#-quick-start) • [Architecture](#-architecture) • [Documentation](#-documentation) • [Contributing](#-contributing)

</div>

---

## 🎯 What is MCP Discovery Hub?

MCP Discovery Hub is a **universal discovery and integration system** for Model Context Protocol (MCP) servers. Inspired by **DLNA (Digital Living Network Alliance)** and **UPnP (Universal Plug and Play)**, it brings the same "zero-configuration" networking philosophy to AI tool discovery. I’m a big fan of both, but please don’t come at me with a 10-slide presentation on how this differs from what I built — I’m just talking about the concept, not starting a holy war.

Just as your TV automatically finds Chromecast devices, your phone discovers AirPlay speakers, and your computer finds network printers, **MCP Discovery Hub automatically finds and connects to MCP servers** on your local network.

### The Problem It Solves

You have multiple MCP servers running across your network (file systems, databases, web scrapers, etc.), but:

- 😫 No easy way to discover them (like UPnP does for media devices)
- 🔌 Each server requires manual configuration
- 🤝 No unified interface to interact with multiple servers
- 🚀 Switching between LLM providers means reconfiguring everything

### The Solution

```
┌─────────────────────────────────────────────────────┐
│  Scan Network → Select Tools → Chat with Any LLM   │
│  (Just like DLNA discovers your smart TV)           │
└─────────────────────────────────────────────────────┘
```

1. **Auto-discover** MCP servers on your network (UPnP-style discovery)
2. **Browse tools** from all discovered servers in one interface
3. **Select tools** you want to use (drag-and-drop style selection)
4. **Chat with your LLM** using the selected tools seamlessly

---

## 🌐 Discovery Protocol: UPnP/DLNA for AI

### How Traditional Discovery Works

**UPnP/DLNA Discovery Process:**

```
1. Device broadcasts: "I'm here! I'm a media server!"
2. Control point listens and catalogs devices
3. User selects device from list
4. Control point connects and uses device services
```

**MCP Discovery Hub Process:**

```
1. Hub scans network: "Who's an MCP server?"
2. Servers respond with capabilities (tools)
3. User selects tools from list
4. Hub connects LLM to selected tools
```

### Why This Matters

Just like **DLNA** made it trivial to:

- Stream videos from your phone to TV
- Play music from computer to speakers
- Share photos across devices

**MCP Discovery Hub** makes it trivial to:

- Connect AI to file systems
- Integrate databases with LLMs
- Combine multiple tools seamlessly

**Zero configuration. Just works.™**

---

## ✨ Features

### 🔍 **Real-time Network Discovery**

- Automatically scans your local network for MCP servers
- Servers appear instantly as they're discovered (WebSocket streaming)
- Configurable port ranges and scan settings
- Beautiful animated UI as servers are found

### 💬 **Integrated Chat Portal**

- Chat directly with your LLM using selected MCP tools
- Streaming responses for real-time interaction
- Support for multiple LLM providers:
  - 🦙 Ollama (local)
  - 🤖 OpenAI (GPT-4, GPT-3.5)
  - 🧠 Claude (Anthropic)
  - ✨ Gemini (Google)
  - ⚡ vLLM (self-hosted)

### 🛠️ **Tool Management**

- Visual tool browser with descriptions and parameters
- Multi-select tools from different servers
- Export/import tool configurations
- Active tools sidebar in chat interface

### 🎨 **Modern UI/UX**

- Beautiful dark theme with purple accents
- Smooth animations and transitions
- Real-time connection status indicators
- Responsive design (desktop, tablet, mobile)

### 🔌 **WebSocket Architecture**

- Real-time bidirectional communication
- Auto-reconnection on disconnect
- Live server discovery updates
- Streaming chat responses

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.8+**
- **Node.js 16+** (for frontend)
- **An LLM provider** (e.g., Ollama installed locally)

### Installation

#### 1. Clone the Repository

```bash
git clone https://github.com/kunwarmahen/mcp-discovery-hub.git
cd mcp-discovery-hub
```

#### 2. Backend Setup

```bash
# Create virtual environment
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install fastapi uvicorn httpx aiohttp pydantic websockets python-dotenv

or

pip install -r requirements.txt

# Run the backend
python mcp_discovery.py
```

Backend runs on `http://localhost:8000`

#### 3. Frontend Setup

```bash
# Create React app
npm create vite@latest frontend -- --template react
cd frontend

# Install dependencies
npm install
npm install lucide-react axios

# Install Tailwind CSS
npm install -D tailwindcss@3 postcss autoprefixer
npx tailwindcss init -p

# Copy the App.jsx component (from artifacts above)
# Then run:
npm run dev
```

Frontend runs on `http://localhost:5173`

#### 4. Start an LLM (Example: Ollama)

```bash
# Install Ollama (if not already installed)
# Visit: https://ollama.ai

# Pull a model
ollama pull qwen2.5:14b

# Run Ollama
ollama serve
```

#### 5. (Optional) Run Sample MCP Server

```bash
# In a new terminal
python sample_mcp_server.py
```

Runs on `http://localhost:3000`

### First Run

1. Open `http://localhost:5173` in your browser
2. Click **"Scan Network"** - watch servers appear in real-time! 🎉
3. Click on tools to select them (they turn purple)
4. Go to **"LLM Configuration"** tab and configure your LLM
5. Go to **"Chat Portal"** and start chatting with your tools!

---

## 🏗️ Architecture

### Discovery Protocol Comparison

| Feature                    | UPnP/DLNA          | MCP Discovery Hub              |
| -------------------------- | ------------------ | ------------------------------ |
| **Purpose**                | Find media devices | Find AI tool servers           |
| **Discovery**              | SSDP broadcast     | Network scanning + HTTP probes |
| **Service Description**    | XML descriptors    | JSON tool schemas              |
| **Control Protocol**       | SOAP/HTTP          | REST/WebSocket                 |
| **Auto-configuration**     | ✅ Yes             | ✅ Yes                         |
| **Zero-config networking** | ✅ Yes             | ✅ Yes                         |

### System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     Frontend (React)                     │
│  ┌────────────┐  ┌──────────┐  ┌──────────────────┐   │
│  │ Discovery  │  │   Chat   │  │  Configuration   │   │
│  │    Tab     │  │  Portal  │  │       Tab        │   │
│  │ (Like DLNA │  │          │  │                  │   │
│  │  Browser)  │  │          │  │                  │   │
│  └────────────┘  └──────────┘  └──────────────────┘   │
└───────────────────────┬─────────────────────────────────┘
                        │ WebSocket (Real-time discovery)
                        ↓
┌─────────────────────────────────────────────────────────┐
│         Discovery Hub (FastAPI) - Control Point         │
│  ┌──────────────┐  ┌────────────┐  ┌────────────────┐ │
│  │   Network    │  │  WebSocket │  │   LLM Proxy    │ │
│  │   Scanner    │  │   Server   │  │   (Multi-LLM)  │ │
│  │ (UPnP-style) │  │            │  │                │ │
│  └──────────────┘  └────────────┘  └────────────────┘ │
└───────────┬─────────────────────────────┬───────────────┘
            │                             │
            ↓ (Discovers via HTTP)        ↓
┌───────────────────────┐     ┌──────────────────────┐
│   MCP Servers         │     │   LLM Providers      │
│  (Like DLNA Devices)  │     │  • Ollama            │
│  ┌─────────────────┐  │     │  • OpenAI            │
│  │ File System MCP │  │     │  • Claude            │
│  │ Database MCP    │  │     │  • Gemini            │
│  │ Web Scraper MCP │  │     │  • vLLM              │
│  │ Custom MCP ...  │  │     └──────────────────────┘
│  └─────────────────┘  │
│  Each exposes:        │
│  • /mcp/info (desc.)  │
│  • /execute (control) │
└───────────────────────┘
```

### Discovery Process (UPnP-Inspired)

```
┌─────────────┐         ┌──────────────┐         ┌─────────────┐
│   Client    │         │ Discovery Hub│         │ MCP Server  │
│ (Frontend)  │         │ (Control Pt) │         │  (Device)   │
└──────┬──────┘         └──────┬───────┘         └──────┬──────┘
       │                       │                        │
       │ 1. Request Scan       │                        │
       │──────────────────────>│                        │
       │                       │                        │
       │                       │ 2. Probe Network       │
       │                       │  (HTTP GET /mcp/)      │
       │                       │───────────────────────>│
       │                       │                        │
       │                       │ 3. Service Description │
       │                       │<───────────────────────│
       │                       │   (Tools, capabilities)│
       │                       │                        │
       │ 4. Server Discovered  │                        │
       │<──────────────────────│                        │
       │   (Real-time update)  │                        │
       │                       │                        │
       │ 5. Select Tools       │                        │
       │──────────────────────>│                        │
       │                       │                        │
       │ 6. Chat + Tool Call   │                        │
       │──────────────────────>│ 7. Execute Tool        │
       │                       │───────────────────────>│
       │                       │                        │
       │                       │ 8. Tool Result         │
       │                       │<───────────────────────│
       │ 9. LLM Response       │                        │
       │<──────────────────────│                        │
       │   (Streaming)         │                        │
```

### Component Breakdown

| Component           | Technology              | Purpose                                               | Analog                 |
| ------------------- | ----------------------- | ----------------------------------------------------- | ---------------------- |
| **Frontend**        | React + Vite + Tailwind | User interface with real-time updates                 | DLNA Control Point App |
| **Discovery Hub**   | FastAPI + WebSocket     | Network scanning, WebSocket server, LLM proxy         | UPnP Control Point     |
| **MCP Servers**     | FastAPI                 | Individual tool servers (file system, database, etc.) | DLNA Media Servers     |
| **LLM Integration** | httpx + async           | Multi-provider LLM communication                      | Media Renderers        |

---

## 📖 Documentation

### API Endpoints

#### REST API

| Endpoint        | Method | Description                     |
| --------------- | ------ | ------------------------------- |
| `/scan`         | POST   | Trigger network scan            |
| `/servers`      | GET    | Get all discovered servers      |
| `/execute-tool` | POST   | Execute a tool on an MCP server |
| `/chat`         | POST   | Send chat message to LLM        |

#### WebSocket

| Message Type        | Direction       | Description                |
| ------------------- | --------------- | -------------------------- |
| `scan`              | Client → Server | Request network scan       |
| `chat`              | Client → Server | Send chat message          |
| `server_discovered` | Server → Client | New server found           |
| `chat_chunk`        | Server → Client | Streaming chat response    |
| `initial_servers`   | Server → Client | Current servers on connect |
| `error`             | Server → Client | Error message              |

### Creating Custom MCP Servers

#### Using FastAPI (Manual Implementation)

```python
ffrom fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any
import uuid

app = FastAPI()

sessions = {}

@app.post("/mcp")
async def mcp_endpoint(
    request: dict,
    mcp_session_id: Optional[str] = Header(None, alias="Mcp-Session-Id")
):
    method = request.get("method")
    msg_id = request.get("id")

    if method == "initialize":
        session_id = str(uuid.uuid4())
        sessions[session_id] = {"initialized": True}

        return JSONResponse(
            content={
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {
                        "name": "My Custom MCP Server",
                        "version": "1.0.0"
                    },
                    "capabilities": {"tools": {}}
                }
            },
            headers={"Mcp-Session-Id": session_id}
        )

    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "tools": [
                    {
                        "name": "my_tool",
                        "description": "Does something cool",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "input": {
                                    "type": "string",
                                    "description": "Input text"
                                }
                            },
                            "required": ["input"]
                        }
                    }
                ]
            }
        }

    elif method == "tools/call":
        tool_name = request["params"]["name"]
        arguments = request["params"]["arguments"]

        if tool_name == "my_tool":
            result = f"Processed: {arguments['input']}"
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{
                        "type": "text",
                        "text": result
                    }]
                }
            }

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {
                "code": -32602,
                "message": "Tool not found"
            }
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3003)
```

#### Using FastMCP (Simplified)

```python
from mcp.server.fastmcp import FastMCP
from pydantic import Field
from dotenv import load_dotenv
import os

load_dotenv()

mcp = FastMCP(
    name="My Custom MCP Server",
    host="0.0.0.0",
    port=3003
)

@mcp.tool(
    title="My Tool",
    description="Does something cool"
)
def my_tool(input: str = Field(..., description="Input text")) -> str:
    return f"Processed: {input}"

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
```

---

## 🎓 Usage Examples

### Example 1: File Operations

```
1. Scan network → Find "File System MCP"
2. Select tools: read_file, write_file, list_directory
3. Chat: "List files in ./data, read config.json, and create summary.txt"
4. LLM uses tools automatically to complete the task
```

### Example 2: Database Analysis

```
1. Discover "Database MCP" server
2. Select: query_sql, describe_table
3. Chat: "Show me the schema of users table and count total records"
4. Get instant results with tool integration
```

### Example 3: Multi-Server Workflow

```
1. Select tools from multiple servers:
   - File System: read_file
   - Database: query_sql
   - Web Scraper: fetch_url
2. Chat: "Read data.json, query matching records, scrape additional info"
3. LLM orchestrates multiple tools across servers
```

---

## 🔧 Configuration

### Backend Configuration

Edit `mcp_discovery.py`:

```python
# Network range to scan
def get_network_range():
    return "192.168.1.0/24"  # Your network

# Default ports to scan
DEFAULT_PORTS = [3000, 3001, 3002, 8080, 9000, 5000]

# WebSocket configuration
WEBSOCKET_HEARTBEAT_INTERVAL = 30  # seconds
MAX_RECONNECT_ATTEMPTS = 5
```

### Frontend Configuration

Edit `src/api.js`:

```javascript
// Backend URL
const API_BASE_URL = "http://localhost:8000";
const WS_URL = "ws://localhost:8000/ws";

// Scan settings
const DEFAULT_SCAN_PORTS = [3000, 3001, 3002, 8080, 9000];
const SCAN_TIMEOUT = 10000; // ms
```

---

## 🧪 Testing

### Run Tests

```bash
# Backend tests
pytest tests/

# Frontend tests
npm test

# E2E tests
npm run test:e2e
```

### Manual Testing

```bash
# Test WebSocket connection
wscat -c ws://localhost:8000/ws

# Test REST API
curl http://localhost:8000/servers

# Test sample MCP server
curl http://localhost:3000/mcp/info
```

---

## 🤝 Contributing

We welcome contributions! Here's how you can help:

### Areas for Contribution

- 🐛 **Bug fixes** - Found a bug? Submit a PR!
- ✨ **New features** - Add authentication, tool analytics, etc.
- 📚 **Documentation** - Improve guides and examples
- 🎨 **UI/UX** - Design improvements and new themes
- 🔌 **Integrations** - Support for more LLM providers
- 🧪 **Tests** - Increase test coverage

### Development Setup

```bash
# Fork the repo
git clone https://github.com/kunwarmahen/mcp-discovery-hub.git
cd mcp-discovery-hub

# Create a branch
git checkout -b feature/your-feature-name

# Make changes and test
# ...

# Commit and push
git add .
git commit -m "Add: your feature description"
git push origin feature/your-feature-name

# Open a Pull Request on GitHub
```

### Code Style

- **Python**: Follow PEP 8, use `black` for formatting
- **JavaScript**: Use ESLint + Prettier
- **Commits**: Use conventional commits (feat:, fix:, docs:, etc.)

---

## 📝 Roadmap

### Version 1.0 (Current) ✅

- [x] Real-time network discovery
- [x] WebSocket integration
- [x] Multi-LLM support
- [x] Chat interface
- [x] Tool selection UI

### Version 1.1 (Planned)

- [ ] Authentication & user management
- [ ] Persistent chat history
- [ ] Tool usage analytics
- [ ] Server health monitoring
- [ ] Custom tool configurations

### Version 2.0 (Future)

- [ ] Multi-user collaboration
- [ ] Cloud deployment support
- [ ] Advanced tool chaining
- [ ] Visual workflow builder
- [ ] Plugin system

---

## 🆘 Troubleshooting

### Servers Not Discovered

**Problem**: Scan completes but no servers found

**Solutions**:

- ✅ Ensure MCP servers are running (`curl http://localhost:3000/mcp/info`)
- ✅ Check firewall settings
- ✅ Verify network range in backend config
- ✅ Try scanning specific IPs first

### WebSocket Connection Failed

**Problem**: Red dot showing "Disconnected"

**Solutions**:

- ✅ Backend running? (`curl http://localhost:8000/servers`)
- ✅ Check browser console for errors
- ✅ Verify WebSocket URL in `src/api.js`
- ✅ Check CORS configuration

### Chat Not Working

**Problem**: Messages not sending or no response

**Solutions**:

- ✅ Tools selected? (Check sidebar)
- ✅ LLM configured correctly? (Check config tab)
- ✅ LLM running? (`curl http://localhost:11434/api/tags` for Ollama)
- ✅ Check backend logs for errors

### Tools Not Executing

**Problem**: LLM tries to use tool but fails

**Solutions**:

- ✅ MCP server online? (Check status badge)
- ✅ Tool parameters correct? (Check server logs)
- ✅ Network connectivity between hub and MCP server?

For more help, see [Troubleshooting Guide](docs/troubleshooting.md) or [open an issue](https://github.com/kunwarmahen/mcp-discovery-hub/issues).

---

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- [Model Context Protocol](https://modelcontextprotocol.io) - For the MCP specification
- [FastAPI](https://fastapi.tiangolo.com/) - Amazing Python web framework
- [React](https://react.dev/) - UI library
- [Tailwind CSS](https://tailwindcss.com/) - Styling framework
- [Lucide](https://lucide.dev/) - Beautiful icons
- [Ollama](https://ollama.ai/) - Local LLM runtime

---

## 📞 Contact & Support

- **Issues**: [GitHub Issues](https://github.com/kunwarmahen/mcp-discovery-hub/issues)
- **Discussions**: [GitHub Discussions](https://github.com/kunwarmahen/mcp-discovery-hub/discussions)

---

## ⭐ Star History

If you find this project useful, please consider giving it a star! ⭐

[![Star History Chart](https://api.star-history.com/svg?repos=kunwarmahen/mcp-discovery-hub&type=Date)](https://star-history.com/#kunwarmahen/mcp-discovery-hub&Date)

---

<div align="center">

**Built with ❤️ by developers, for developers**

[Documentation](docs/) • [Examples](examples/) • [FAQ](docs/faq.md) • [Changelog](CHANGELOG.md)

</div>
