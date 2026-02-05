"""API client for communicating with the backend."""
import requests
from typing import Dict, Any, Optional


class APIClient:
    """Client for making API requests to the backend."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
    
    def chat(self, message: str, conversation_history: list) -> str:
        """Send a chat message and get response."""
        try:
            response = requests.post(
                f"{self.base_url}/chat",
                json={"message": message, "conversation_history": conversation_history},
                timeout=30
            )
            if response.status_code == 200:
                return response.json()["response"]
            return f"Error: {response.status_code}"
        except requests.exceptions.ConnectionError:
            return "Error: Cannot connect to API server."
        except Exception as e:
            return f"Error: {str(e)}"
    
    def upload_file(self, uploaded_file) -> Dict[str, Any]:
        """Upload a file and get analysis result."""
        try:
            files = {
                "file": (
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    uploaded_file.type or "application/octet-stream"
                )
            }
            response = requests.post(
                f"{self.base_url}/upload-file",
                files=files,
                timeout=60
            )
            if response.status_code == 200:
                return response.json()
            return {"success": False, "message": f"Server error: {response.status_code}"}
        except requests.exceptions.ConnectionError:
            return {"success": False, "message": "Cannot connect to API server."}
        except Exception as e:
            return {"success": False, "message": f"Error: {str(e)}"}
    
    def confirm_bulk_create(self, operation_id: str, confirmed: bool) -> Dict[str, Any]:
        """Confirm or cancel bulk employee creation."""
        try:
            response = requests.post(
                f"{self.base_url}/confirm-bulk-create",
                json={"operation_id": operation_id, "confirmed": confirmed},
                timeout=60
            )
            if response.status_code == 200:
                return response.json()
            return {"success": False, "message": f"Server error: {response.status_code}"}
        except Exception as e:
            return {"success": False, "message": f"Error: {str(e)}"}
    
    def download_employees(self) -> Optional[Dict[str, Any]]:
        """Download employee Excel file."""
        try:
            response = requests.get(f"{self.base_url}/download-employees", timeout=30)
            if response.status_code == 200:
                content_disp = response.headers.get("Content-Disposition", "")
                if "filename=" in content_disp:
                    filename = content_disp.split("filename=")[1].strip('"')
                else:
                    from datetime import datetime
                    filename = f"employees_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
                return {"success": True, "data": response.content, "filename": filename}
            elif response.status_code == 404:
                return {"success": False, "error": "No employees found to export."}
            else:
                return {"success": False, "error": f"Server error: {response.status_code}"}
        except requests.exceptions.ConnectionError:
            return {"success": False, "error": "Cannot connect to API server."}
        except Exception as e:
            return {"success": False, "error": str(e)}


# Global API client instance
api_client = APIClient()

