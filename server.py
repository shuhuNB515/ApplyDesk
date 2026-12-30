"""ApplyDesk 本地服务。"""
import http.client
import ipaddress
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from urllib.parse import urlsplit

ADDRESS = ("127.0.0.1", 18563)
INDEX = (Path(sys.executable).parent.parent/"Resources/index.html" if getattr(sys,"frozen",False) else Path(__file__).with_name("index.html"))


def local_chat(prompt):
    import socket,time,secrets,tempfile
    model=Path.home()/'Library/Application Support/ApplyDesk/Models/Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
    import shutil
    exe=shutil.which('llama-server')
    if not exe or not model.is_file():raise OSError('请安装 llama.cpp 和模型')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as folder:
        key=secrets.token_urlsafe(32);f=Path(folder)/'auth';f.write_text(key)
        proc=subprocess.Popen([str(exe),'--offline','--no-webui','--log-disable','--host','127.0.0.1','--port',str(port),'--api-key-file',str(f),'-m',str(model),'-c','16384','-np','1','-a','Qwen3-4B-Instruct-2507'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(240):
                if proc.poll() is not None:raise OSError('模型启动失败')
                probe=http.client.HTTPConnection('127.0.0.1',port,timeout=1)
                try:
                    probe.request('GET','/health')
                    if probe.getresponse().status==200:break
                except OSError:pass
                finally:probe.close()
                time.sleep(.2)
            else:raise OSError('加载超时')
            return _chat(dict(base=f'http://127.0.0.1:{port}/v1',key=key,model='Qwen3-4B-Instruct-2507',prompt=prompt))
        finally:
            if proc.poll() is None:proc.terminate()
            try:proc.wait(4)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

import threading
_local_lock=threading.Lock()
def chat(d):
    if d.get('base')=='http://127.0.0.1:18464/v1':
        if not isinstance(d.get('prompt'),str) or not d['prompt'].strip():raise ValueError
        with _local_lock:return local_chat(d['prompt'])
    return _chat(d)

def _chat(d):
    for field in ("base", "model", "prompt"):
        if not isinstance(d.get(field), str) or not d[field].strip():
            raise ValueError
    if not isinstance(d.get("key", ""), str) or any(c in d.get("key", "") for c in "\r\n"):
        raise ValueError
    url = urlsplit(d["base"].strip())
    host = url.hostname
    if not host or url.username is not None or url.query or url.fragment:
        raise ValueError
    if url.scheme == "https":
        connection = http.client.HTTPSConnection
    elif url.scheme == "http" and (host == "localhost" or ipaddress.ip_address(host).is_loopback):
        connection = http.client.HTTPConnection
    else:
        raise ValueError
    path = url.path.rstrip("/")
    if not path.endswith("/chat/completions"):
        path += "/chat/completions"
    body = json.dumps({"model": d["model"], "messages": [{"role": "user", "content": d["prompt"]}]})
    headers = {"Content-Type": "application/json"}
    key = d.get("key", "").strip()
    if key:
        headers["Authorization"] = "Bearer " + key
    conn = connection(host, url.port, timeout=240 if url.scheme=="http" else 90)
    try:
        conn.request("POST", path, body, headers)
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            raise OSError
        text = json.loads(response.read(8_388_609))["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise OSError
        return {"text": text}
    finally:
        conn.close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        html = isinstance(data, bytes)
        body = data if html else json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8" if html else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-ApplyDesk", "1")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": "请求不受支持"})

    def do_POST(self):
        if self.path != "/api":
            return self.send_error(404)
        host = f"127.0.0.1:{self.server.server_port}"
        if (self.headers.get_all("Host") != [host] or
                self.headers.get_all("Origin") != ["http://" + host]):
            return self.reply(403, {"error": "仅允许本机同源请求"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "仅支持 JSON 请求"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8_388_608:
                raise ValueError
            d = json.loads(self.rfile.read(size).decode())
            if not isinstance(d, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "请求须为有效的 JSON 对象"})
        if d.get("action") == "ai":
            try:
                result = chat(d)
            except (ValueError, AttributeError, TypeError, KeyError):
                return self.reply(400, {"error": "请检查模型参数及地址，仅支持 HTTPS 或本机回环 HTTP"})
            except Exception:
                return self.reply(502, {"error": "模型请求失败，请检查本地 llama.cpp 和 GGUF 文件，或外接模型设置"})
            return self.reply(200, result)
        try:
            if d.get("action")=="jobs":
                import jobs
                try:result=jobs.search(d)
                except Exception:return self.reply(502,{'error':'暂时无法访问招聘官网，请切换来源或稍后再试。已收藏岗位仍可离线使用。'})
                self.reply(200,result)
            elif d.get("action") == "schedule":
                import schedule
                self.reply(200, schedule.run(d))
            elif d.get("action") == "material":
                import materials
                self.reply(200, materials.run(d))
            elif d.get("action") in ("open", "inspect", "fill", "close", "boss_list", "boss_greet", "boss_pause", "boss_watch", "boss_reply", "submit_preview", "submit_confirm"):
                import forms
                self.reply(200, forms.run(d))
            else:
                self.reply(400, {"error": "未知操作"})
        except Exception:
            self.reply(500, {"error": "表单操作失败"})

    def do_GET(self):
        if self.path != "/":
            return self.send_error(404)
        try:
            page = INDEX.read_bytes()
            if b'<!--modules-->' in page:
                parts = [INDEX.with_name(n).read_bytes() for n in ('boss.html', 'materials.html', 'schedule.html', 'desk.html', 'notice.html', 'actions.html') if INDEX.with_name(n).is_file()]
                page = page.replace(b'<!--modules-->', b'\n'.join(parts))
        except OSError:
            return self.reply(500, {"error": "无法读取首页"})
        self.reply(200, page)


def launch(address=ADDRESS):
    url = f"http://{address[0]}:{address[1]}/"
    chrome = ["/usr/bin/open", "-na", "Google Chrome", "--args", "--app=" + url]
    try:
        server = ThreadingHTTPServer(address, Handler)
    except OSError:
        probe = http.client.HTTPConnection(*address, timeout=2)
        try:
            probe.request("GET", "/")
            if probe.getresponse().getheader("X-ApplyDesk") != "1":
                raise SystemExit("端口已被其他程序占用")
        finally:
            probe.close()
        subprocess.run(chrome, check=True)
        return
    with server:
        import schedule
        schedule.start()
        if "--app" in sys.argv:
            subprocess.run(chrome, check=True)
        server.serve_forever()


if __name__ == "__main__":
    launch()
