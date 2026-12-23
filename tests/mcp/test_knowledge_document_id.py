import unittest

from fastapi.testclient import TestClient

from bintu.settings import Settings
from main import create_app


class KnowledgeDocumentIdTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(Settings(api_key="", require_auth=False)))

    def _call(self, **args):
        return self.client.post("/mcp", json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "knowledge", "arguments": {
                "domain": "knowledge", "action": "ask_knowledge",
                "query": "x", **args}}})

    def test_malformed_document_id_is_a_tool_error(self):
        r = self._call(document_id="does-not-exist")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["result"]["isError"])

    def test_malformed_collection_id_is_a_tool_error(self):
        r = self._call(document_id="123e4567-e89b-12d3-a456-426614174000",
                       collection_id="nope")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
