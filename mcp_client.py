"""
mcp_client.py
=============
Resmi Model Context Protocol (MCP 2.x) İstemcisi (Client Bridge)
- MCP Host (Streamlit / app.py) ile MCP Server (festo_mcp_server.py) arasında JSON-RPC 2.0 köprüsü kurar.
- Ajanın araç listesini (tools/list) ve araç çağrılarını (tools/call) yönetir.
"""

import json
import time
from typing import Dict, Any, List
import festo_mcp_server as server_module

class FestoMCPClient:
    """Endüstriyel MCP İstemcisi"""

    def __init__(self, server_name: str = "Festo-Station5-Industrial-Server"):
        self.server_name = server_name
        self.server = server_module.mcp_server
        self.rpc_id_counter = 100

    def list_tools(self) -> List[Dict[str, Any]]:
        """MCP Sunucusunda kayıtlı standart araçları listeler (JSON-RPC: tools/list)."""
        return [
            {
                "name": "search_festo_sop",
                "description": "Festo EGSL Standart Bakım Kılavuzunda (SOP) arıza koduna göre arama yapar.",
                "input_schema": {"type": "object", "properties": {"fault_code": {"type": "string"}}, "required": ["fault_code"]}
            },
            {
                "name": "get_live_plc_telemetry",
                "description": "Beckhoff TwinCAT 3 PLC'den veya Redis'ten anlık telemetri verisini okur.",
                "input_schema": {"type": "object", "properties": {"axis_name": {"type": "string"}}}
            },
            {
                "name": "calculate_z_score",
                "description": "Endüstriyel Altın Referansa (Golden Baseline) göre Z-Score istatistiksel sapmasını hesaplar.",
                "input_schema": {"type": "object", "properties": {"metric_name": {"type": "string"}, "observed_value": {"type": "number"}}, "required": ["metric_name", "observed_value"]}
            },
            {
                "name": "dispatch_erp_work_order",
                "description": "Fabrika SAP / Maximo ERP sistemine resmi bakım iş emri kaydı açar.",
                "input_schema": {"type": "object", "properties": {"axis": {"type": "string"}, "fault_code": {"type": "string"}, "work_order_text": {"type": "string"}}, "required": ["axis", "fault_code"]}
            }
        ]

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        MCP Sunucusuna JSON-RPC 2.0 çağrısı yapar (tools/call).
        """
        self.rpc_id_counter += 1
        rpc_request = {
            "jsonrpc": "2.0",
            "id": self.rpc_id_counter,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            }
        }

        start_time = time.time()
        tool_func = getattr(server_module, tool_name, None)

        if not tool_func:
            rpc_response = {
                "jsonrpc": "2.0",
                "id": self.rpc_id_counter,
                "error": {"code": -32601, "message": f"Method not found: {tool_name}"}
            }
        else:
            try:
                raw_result = tool_func(**arguments)
                try:
                    parsed_result = json.loads(raw_result)
                except Exception:
                    parsed_result = raw_result

                rpc_response = {
                    "jsonrpc": "2.0",
                    "id": self.rpc_id_counter,
                    "result": {
                        "content": [
                            {"type": "text", "text": raw_result}
                        ],
                        "structured_data": parsed_result,
                        "isError": False
                    }
                }
            except Exception as e:
                rpc_response = {
                    "jsonrpc": "2.0",
                    "id": self.rpc_id_counter,
                    "error": {"code": -32000, "message": str(e)}
                }

        duration_ms = round((time.time() - start_time) * 1000.0, 2)
        return {
            "request": rpc_request,
            "response": rpc_response,
            "duration_ms": duration_ms
        }

if __name__ == "__main__":
    client = FestoMCPClient()
    print("Mevcut MCP Araçları:")
    for t in client.list_tools():
        print(f" - {t['name']}: {t['description']}")

    print("\nÖrnek JSON-RPC 2.0 Tool Call:")
    call_res = client.call_tool("search_festo_sop", {"fault_code": "KILAVUZ_RAY_KIRLENMESI"})
    print("İstek:")
    print(json.dumps(call_res["request"], indent=2))
    print("Cevap (Özet):")
    print(json.dumps(call_res["response"]["result"]["structured_data"]["source"], indent=2))
