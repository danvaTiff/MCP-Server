#!/usr/bin/env python3

"""
Brimag MCP Server - Simplified Implementation

A simplified Model Context Protocol server that provides tools for interacting with the Brimag API.
This version works with standard JSON-RPC and can be easily adapted to the official MCP protocol.
"""

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BrimagConfig(BaseModel):
    api_base_url: str = "http://localhost:8000"
    api_key: str = ""
    timeout: int = 30
    retry_attempts: int = 3

class BrimagMCPServer:
    def __init__(self, config_path: str = "config.json"):
        self.config = self._load_config(config_path)
        self.http_client = None
        self.tools = self._get_available_tools()

    def _load_config(self, config_path: str) -> BrimagConfig:
        """Load configuration from file"""
        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file) as f:
                config_data = json.load(f)
            return BrimagConfig(**config_data)
        else:
            logger.warning(f"Config file {config_path} not found, using defaults")
            return BrimagConfig()

    def _get_available_tools(self) -> List[Dict[str, Any]]:
        """Get list of available MCP tools"""
        return [
            {
                "name": "get_customer",
                "description": "Get customer information by phone number, including their address and products",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "phone": {
                            "type": "string",
                            "description": "Customer phone number"
                        },
                        "company": {
                            "type": "string",
                            "description": "Company code (default: 20)",
                            "default": "20"
                        }
                    },
                    "required": ["phone"]
                }
            },
            {
                "name": "get_schedules",
                "description": "Get available time slots for scheduling a service call",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "customer_id": {
                            "type": "string",
                            "description": "Customer ID"
                        },
                        "product_id": {
                            "type": "string",
                            "description": "Product ID"
                        },
                        "product_type": {
                            "type": "string",
                            "description": "Product type code"
                        },
                        "company": {
                            "type": "string",
                            "description": "Company code (default: 20)",
                            "default": "20"
                        }
                    },
                    "required": ["customer_id", "product_id", "product_type"]
                }
            },
            {
                "name": "create_service_call",
                "description": "Create a new service call appointment",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "customer_id": {
                            "type": "string",
                            "description": "Customer ID"
                        },
                        "product_id": {
                            "type": "string",
                            "description": "Product ID"
                        },
                        "product_desc": {
                            "type": "string",
                            "description": "Product description"
                        },
                        "product_type": {
                            "type": "string",
                            "description": "Product type code"
                        },
                        "date": {
                            "type": "string",
                            "description": "Service date in DD/MM/YYYY format"
                        },
                        "time_code": {
                            "type": "integer",
                            "description": "Time slot code"
                        },
                        "description": {
                            "type": "string",
                            "description": "Service call description/issue"
                        },
                        "stp": {
                            "type": "integer",
                            "description": "STP code (default: 100)",
                            "default": 100
                        }
                    },
                    "required": ["customer_id", "product_id", "product_desc", "product_type", "date", "time_code", "description"]
                }
            }
        ]

    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client"""
        if not self.http_client:
            self.http_client = httpx.AsyncClient(timeout=self.config.timeout)
        return self.http_client

    async def _make_request(self, endpoint: str, params: Optional[Dict] = None, method: str = "GET", json_data: Optional[Dict] = None) -> Dict:
        """Make HTTP request to Brimag API"""
        client = await self._get_http_client()

        url = f"{self.config.api_base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        try:
            if method == "POST":
                response = await client.post(url, json=json_data or {}, headers=headers)
            else:
                response = await client.get(url, params=params or {}, headers=headers)
            response.raise_for_status()

            # Handle malformed JSON from Brimag API (sometimes returns multiple JSON objects)
            response_text = response.text
            try:
                return response.json()
            except json.JSONDecodeError:
                # Try to extract the first valid JSON object
                # The API sometimes returns: {...}{...} (two JSON objects concatenated)
                logger.warning(f"Malformed JSON response, attempting to parse first object")
                # Find the first complete JSON object
                brace_count = 0
                first_json_end = 0
                for i, char in enumerate(response_text):
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            first_json_end = i + 1
                            break

                if first_json_end > 0:
                    first_json = response_text[:first_json_end]
                    return json.loads(first_json)
                else:
                    raise Exception(f"Could not parse JSON response: {response_text[:200]}")

        except httpx.HTTPError as e:
            logger.error(f"HTTP error: {e}")
            raise Exception(f"API request failed: {e}")

    async def get_customer(self, phone: str, company: str = "20") -> str:
        """Get customer information by phone number"""
        json_data = {
            "Company": company,
            "Phone": phone
        }

        data = await self._make_request("GetCustomer", method="POST", json_data=json_data)

        # Check if customer was found
        if not data or data.get("Status") != 1:
            return f"No customer found with phone number {phone}."

        customer_data = data.get("CustomerData", {})
        if not customer_data:
            return f"No customer found with phone number {phone}."

        result = f"**Customer Information**\n\n"
        result += f"**Name**: {customer_data.get('CustomerName', 'Unknown')}\n"
        result += f"**Phone**: {phone}\n"
        result += f"**Customer ID**: {customer_data.get('Customer', 'N/A')}\n"

        # Address information
        result += f"\n**Address**:\n"
        street = customer_data.get('Street', '')
        num = customer_data.get('Num', '')
        city = customer_data.get('City', '')
        entrance = customer_data.get('Entrance', '')
        floor = customer_data.get('Floor', '')
        apartment = customer_data.get('Appartment', '')

        result += f"{street} {num}"
        if entrance:
            result += f", Entrance {entrance}"
        if floor:
            result += f", Floor {floor}"
        if apartment:
            result += f", Apt {apartment}"
        result += f"\n{city}\n"

        products = data.get("Products", [])
        if products:
            result += f"\n**Products ({len(products)}):**\n"
            for prod in products:
                result += f"• {prod.get('ProductDesc', 'Unknown')} (ID: {prod.get('Product', 'N/A')})\n"
                result += f"  Type: {prod.get('ProductType', 'N/A')}"
                if prod.get('SerialNum'):
                    result += f" | Serial: {prod['SerialNum']}"
                result += "\n"
        else:
            result += f"\n**Products**: No products registered\n"

        return result

    async def list_appointments(self, technician_id: Optional[str] = None,
                               status: Optional[str] = None,
                               limit: int = 50) -> str:
        """List appointments - Note: Real Brimag API doesn't have a list appointments endpoint.
        This is a placeholder. Use get_customer with a phone number instead."""
        return """The Brimag API doesn't have a direct 'list appointments' endpoint.
        
To get customer information and their products, use:
- Get customer by phone number

To check available schedules for service, you need:
1. Customer information (use get_customer)
2. Product information from the customer's products
3. Then call get_schedules with that information

Would you like to search for a specific customer by phone number?"""

    async def get_schedules(self, customer_id: str, product_id: str, product_type: str, company: str = "20") -> str:
        """Get available schedules for service call

        Note: The Brimag API requires full CustomerData object. This is a simplified version.
        For production, we need to get customer info first or pass it through.
        """
        # For now, create minimal CustomerData structure
        json_data = {
            "Company": company,
            "CustomerData": {
                "Customer": int(customer_id)
            },
            "ProductData": {
                "Product": product_id
            },
            "Stp": 100,
            "Tln": ""
        }

        data = await self._make_request("GetSchedules", method="POST", json_data=json_data)

        # Check if API returned an error
        if not data or data.get("Status") == 0:
            error_msg = data.get("StatusDescription", "Unknown error") if data else "No response"
            return f"Could not get schedules: {error_msg}"

        # Check for schedules list
        schedules = data.get("List", [])

        if not schedules:
            return "No schedules available for this product at the moment."

        result = f"**Available Time Slots**\n\n"
        result += f"Found {len(schedules)} available slots:\n\n"

        # Group by date
        dates = {}
        for slot in schedules:
            date = slot.get("Date", "Unknown")
            if date not in dates:
                dates[date] = []
            dates[date].append(slot)

        # Display schedules
        for date, slots in list(dates.items())[:7]:  # Limit to first 7 days
            result += f"📅 **{date}**\n"
            for slot in slots:
                time_code = slot.get("TimeCode", "N/A")
                from_time = slot.get("FromTime", "")
                to_time = slot.get("ToTime", "")
                employee = slot.get("Employee", "")
                result += f"   • Slot {time_code}: {from_time}-{to_time}"
                if employee:
                    result += f" (Technician: {employee})"
                result += "\n"
            result += "\n"

        if len(dates) > 7:
            result += f"... and {len(dates) - 7} more dates available\n"

        return result

    async def create_service_call(self, customer_id: str, product_id: str, product_desc: str,
                                 product_type: str, date: str, time_code: int,
                                 description: str, stp: int = 100) -> str:
        """Create a new service call"""
        json_data = {
            "customer_data": {
                "Customer": int(customer_id)
            },
            "product": {
                "Product": product_id,
                "ProductDesc": product_desc,
                "ProductType": product_type
            },
            "schedule_slot": {
                "Date": date,
                "TimeCode": time_code
            },
            "description": description,
            "stp": stp,
            "tln": ""
        }

        data = await self._make_request("CreateServiceCall", method="POST", json_data=json_data)

        if not data:
            return "Failed to create service call."

        result = f"**Service Call Created Successfully!**\n\n"

        if "ServiceCallNumber" in data:
            result += f"**Service Call Number**: {data['ServiceCallNumber']}\n"

        if "Status" in data:
            result += f"**Status**: {data['Status']}\n"

        if "Message" in data:
            result += f"**Message**: {data['Message']}\n"

        result += f"\n**Details**:\n"
        result += f"Customer: {customer_id}\n"
        result += f"Product: {product_desc} ({product_id})\n"
        result += f"Date: {date}\n"
        result += f"Time Slot: {time_code}\n"
        result += f"Description: {description}\n"

        return result

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> str:
        """Call a specific tool"""
        try:
            if name == "get_customer":
                return await self.get_customer(**arguments)
            elif name == "get_schedules":
                return await self.get_schedules(**arguments)
            elif name == "create_service_call":
                return await self.create_service_call(**arguments)
            elif name == "list_appointments":
                return await self.list_appointments(**arguments)
            else:
                return f"Error: Unknown tool '{name}'"
        except Exception as e:
            logger.error(f"Error calling tool {name}: {e}")
            return f"Error: {str(e)}"

    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle MCP request"""
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")

        if method == "initialize":
            # MCP initialization handshake
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "brimag-mcp",
                        "version": "1.0.0"
                    }
                }
            }
        elif method == "notifications/initialized":
            # Initialization complete notification (no response needed for notifications)
            return None
        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "tools": self.tools
                }
            }
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            result = await self.call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": result
                        }
                    ]
                }
            }
        elif method == "ping":
            # Health check
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {}
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32601,
                    "message": f"Method not found: {method}"
                }
            }

    async def run_stdio(self):
        """Run server with stdio transport"""
        logger.info("Starting Brimag MCP Server...")

        while True:
            try:
                # Read JSON-RPC request from stdin
                line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
                if not line:
                    break

                request = json.loads(line.strip())
                response = await self.handle_request(request)

                # Write JSON-RPC response to stdout
                print(json.dumps(response))
                sys.stdout.flush()

            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON: {e}")
                error_response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32700,
                        "message": "Parse error"
                    }
                }
                print(json.dumps(error_response))
                sys.stdout.flush()
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                break

    async def cleanup(self):
        """Cleanup resources"""
        if self.http_client:
            await self.http_client.aclose()

# CLI interface for testing
async def test_server():
    """Test the server functionality"""
    server = BrimagMCPServer()

    print("🧪 Testing Brimag MCP Server...")
    print("=" * 40)

    try:
        # Test get customer
        print("\n📋 Testing get_customer...")
        result = await server.get_customer(phone="0585236510", company="20")
        print(result)

        print("\n✅ Test completed!")
        print("\nTo test further:")
        print("1. Use get_schedules with customer_id, product_id, and product_type from the customer data")
        print("2. Use create_service_call to create a new service call")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await server.cleanup()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        # Test mode
        asyncio.run(test_server())
    else:
        # MCP server mode
        server = BrimagMCPServer()
        try:
            asyncio.run(server.run_stdio())
        except KeyboardInterrupt:
            logger.info("Server stopped by user")
        finally:
            asyncio.run(server.cleanup())