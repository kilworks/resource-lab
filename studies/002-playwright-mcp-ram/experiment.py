"""Memory of the Playwright MCP server by launch mode, with a functional check (tool list, two isolated pages)."""
import hashlib, json, os, pathlib, queue, subprocess, tempfile, threading, time, urllib.request

import psutil

HOME = pathlib.Path.home()
CLI = max((HOME / "AppData/Local/npm-cache/_npx").glob("*/node_modules/@playwright/mcp/cli.js"), key=lambda p: p.stat().st_mtime)
VERSION = json.loads(CLI.with_name("package.json").read_text())["version"]
NODE = r"C:\Program Files\nodejs\node.exe"
ARGS = ["--headless", "--isolated", "--browser", "chrome", "--output-dir", str(pathlib.Path(tempfile.gettempdir()) / "resource-lab-002")]
SMALL = ["--optimize-for-size", "--max-semi-space-size=1", "--v8-pool-size=1", "--single-threaded-gc"]
PORT = 8977
REPS = 5
BLOCKS = ["1 session", "3 sessions"]
CONDITIONS = {
    "npx": dict(cmd=["cmd", "/c", "npx", "-y", f"@playwright/mcp@{VERSION}"]),
    "direct": dict(cmd=[NODE, str(CLI)]),
    "direct_petit": dict(cmd=[NODE, *SMALL, str(CLI)], env={"UV_THREADPOOL_SIZE": "1"}),
    "http_partage": dict(cmd=[NODE, str(CLI), "--port", str(PORT)], http=True),
}
META = {"playwright_mcp": VERSION, "node": subprocess.run([NODE, "-v"], capture_output=True, text=True).stdout.strip()}
INIT = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "resource-lab", "version": "1"}}


class Stdio:
    def __init__(self, cmd, env):
        self.p = subprocess.Popen([*cmd, *ARGS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env={**os.environ, **env}, creationflags=subprocess.CREATE_NO_WINDOW)
        self.q, self.n = queue.Queue(), 0
        threading.Thread(target=lambda: [self.q.put(line) for line in self.p.stdout], daemon=True).start()

    def call(self, method, params=None, notify=False):
        self.n += 1
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}, **({} if notify else {"id": self.n})}
        self.p.stdin.write((json.dumps(msg) + "\n").encode())
        self.p.stdin.flush()
        while not notify:
            r = json.loads(self.q.get(timeout=60))
            if r.get("id") == self.n:
                return r["result"]


class Http:
    def __init__(self):
        self.sid, self.n = None, 0

    def call(self, method, params=None, notify=False):
        self.n += 1
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}, **({} if notify else {"id": self.n})}
        head = {"content-type": "application/json", "accept": "application/json, text/event-stream", **({"mcp-session-id": self.sid} if self.sid else {})}
        with urllib.request.urlopen(urllib.request.Request(f"http://localhost:{PORT}/mcp", json.dumps(msg).encode(), head), timeout=60) as r:
            self.sid = r.headers.get("mcp-session-id") or self.sid
            for line in r:
                text = line.decode().removeprefix("data: ").strip()
                if not notify and text.startswith("{") and json.loads(text).get("id") == self.n:
                    return json.loads(text)["result"]


def tree(pids):
    """Server processes only: the browser is the same in every condition."""
    seen = {}
    for pid in pids:
        for z in [psutil.Process(pid), *psutil.Process(pid).children(recursive=True)]:
            if z.name().lower() in ("node.exe", "cmd.exe", "conhost.exe"):
                seen[z.pid] = z
    m = [z.memory_info() for z in seen.values()]
    return sum(x.private for x in m) / 2**20, sum(x.rss for x in m) / 2**20, len(m)


def tool(c, name, **args):
    r = c.call("tools/call", {"name": name, "arguments": args})
    text = " ".join(x.get("text", "") for x in r["content"])
    if r.get("isError"):
        raise RuntimeError(text[:200])
    return text


def measure(block, cond):
    n, t0, procs = int(block.split()[0]), time.perf_counter(), []
    try:
        if cond.get("http"):
            procs = [Stdio(cond["cmd"], {})]
            for _ in range(100):
                if any(c.laddr.port == PORT for c in psutil.Process(procs[0].p.pid).net_connections()):
                    break
                time.sleep(0.1)
            clients = [Http() for _ in range(n)]
        else:
            clients = procs = [Stdio(cond["cmd"], cond.get("env", {})) for _ in range(n)]
        tools = []
        for c in clients:
            c.call("initialize", INIT)
            c.call("notifications/initialized", notify=True)
            tools.append(c.call("tools/list")["tools"])
        ready = time.perf_counter() - t0
        time.sleep(3)
        private, ws, count = tree([c.p.pid for c in procs])
        t1 = time.perf_counter()
        pair = clients[:2]
        for i, c in enumerate(pair):  # two pages open together, read back after both: one client must not see the other's
            tool(c, "browser_navigate", url=f"data:text/html,<title>page{i}</title><button>b{i}</button>" + "<p>x</p>" * 300)
        titles = [("page%d" % i) in tool(c, "browser_evaluate", function="() => document.title") for i, c in enumerate(pair)]
        for c in pair:
            tool(c, "browser_snapshot")
        use = time.perf_counter() - t1
        after = tree([c.p.pid for c in procs])[0]
        for c in pair:
            tool(c, "browser_close")
        names = [sorted(t["name"] for t in x) for x in tools]
        return {"private_mb": private, "ws_mb": ws, "processes": count, "private_after_mb": after, "seconds": ready, "use_s": use,
                "identity": [hashlib.sha256(json.dumps(names[0]).encode()).hexdigest()[:12], all(x == names[0] for x in names), all(titles)]}
    finally:
        for c in procs:
            for z in [*psutil.Process(c.p.pid).children(recursive=True), c.p] if c.p.poll() is None else []:
                try:
                    z.kill()
                except psutil.Error:
                    pass
