import json
import sys
import threading
import unittest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock, patch


def serve(case, handler):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    case.addCleanup(httpd.server_close)
    thread = threading.Thread(target=httpd.serve_forever, args=(0.01,))
    thread.start()
    case.addCleanup(thread.join)
    case.addCleanup(httpd.shutdown)
    return httpd.server_port


class ServerTests(unittest.TestCase):
    def setUp(self):
        import server
        self.assertTrue(hasattr(server, "Handler"))
        self.port = serve(self, server.Handler)
        self.origin = f"http://127.0.0.1:{self.port}"

    def request(self, path, body=None, **headers):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        self.addCleanup(conn.close)
        method = "GET" if body is None else "POST"
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        data = response.read()
        if response.getheader("Content-Type", "").startswith("application/json"):
            data = json.loads(data)
        return response.status, data

    def post(self, data, **headers):
        headers.setdefault("Origin", self.origin)
        headers.setdefault("Content-Type", "application/json")
        return self.request("/api", json.dumps(data), **headers)

    def test_forms(self):
        forms = Mock()
        forms.run.return_value = {"fields": ["姓名"]}
        with patch.dict(sys.modules, forms=forms):
            for action in ("open", "inspect", "fill", "close"):
                data = {"action": action, "extra": 1}
                self.assertEqual(self.post(data), (200, forms.run.return_value))
                forms.run.assert_called_with(data)

    def test_request_boundary(self):
        with patch.dict(sys.modules, forms=Mock()) as modules:
            modules["forms"].run.return_value = {}
            for headers, status in [({"Origin": "null"}, 403), ({"Host": "other"}, 403),
                                    ({"Content-Type": "text/plain"}, 415)]:
                self.assertEqual(self.post({"action": "open"}, **headers)[0], status)
            modules["forms"].run.assert_not_called()
        self.assertEqual(self.request("/api", "{}")[0], 403)
        self.assertEqual(self.post([])[0], 400)

    def test_ai(self):
        seen = []

        class Provider(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, self.headers.get("Authorization"), data))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"ok"}}]}')

        base = f"http://127.0.0.1:{serve(self, Provider)}/v1/"
        data = dict(action="ai", base=base, model="m", key="dummy", prompt="你好")
        self.assertEqual(self.post(data), (200, {"text": "ok"}))
        self.assertEqual(seen, [("/v1/chat/completions", "Bearer dummy", {
            "model": "m", "messages": [{"role": "user", "content": "你好"}]})])

    def test_bad_ai_inputs(self):
        data = dict(action="ai", model="m", prompt="p", key="dummy")
        with patch("http.client.HTTPConnection") as send:
            for base in ("http://example.org", "ftp://localhost", "https://user@invalid",
                         "http://127.0.0.1:8080"):
                if base.endswith(":8080"):
                    data["model"] = ""
                status, result = self.post(dict(data, base=base))
                self.assertEqual(status, 400)
                self.assertRegex(result["error"], "[一-龥]")
                self.assertNotIn("dummy", str(result))
            send.assert_not_called()

    def test_app_reuse(self):
        import server
        self.assertTrue(hasattr(server, "launch"))
        with patch("server.INDEX") as index, patch("server.subprocess.run") as chrome:
            index.read_bytes.return_value = b"inline"
            server.launch(("127.0.0.1", self.port))
            self.assertIn("--app=" + self.origin + "/", chrome.call_args.args[0])

    def test_no_redirect(self):
        requests = []

        class Redirect(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                requests.append(self.path)
                self.send_response(307 if len(requests) == 1 else 400)
                self.send_header("Location", "/next")
                self.end_headers()

            do_GET = do_POST

        base = f"http://127.0.0.1:{serve(self, Redirect)}/v1"
        status, result = self.post(dict(action="ai", base=base, model="m", key="dummy", prompt="p"))
        self.assertEqual(requests, ["/v1/chat/completions"])
        self.assertEqual(status, 502)
        self.assertNotIn("dummy", str(result))

    def test_root(self):
        with patch("server.INDEX") as index:
            index.read_bytes.return_value = b"<html>inline</html>"
            self.assertEqual(self.request("/"), (200, index.read_bytes.return_value))
        self.assertEqual(self.request("/server.py")[0], 404)
