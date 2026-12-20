"""Blind test on this machine only: python serve.py, then http://127.0.0.1:8842. Answers: D:/resource-lab-tmp/013/answers.jsonl"""
import http.server, json, os, pathlib, re, time

HERE, WORK = pathlib.Path(__file__).parent, pathlib.Path(os.environ.get("BLIND_WORK", "D:/resource-lab-tmp/013"))
TRIALS, ANSWERS = json.loads((WORK / "trials.json").read_text()), WORK / "answers.jsonl"


def done():
    return len(ANSWERS.read_text().splitlines()) if ANSWERS.exists() else 0


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="application/json"):
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.reply(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/state":
            return self.reply(200, json.dumps({"trials": TRIALS, "done": done()}).encode())
        if re.fullmatch(r"/videos/[0-9a-f]{12}\.mp4", self.path) and (WORK / self.path[1:]).exists():
            return self.reply(200, (WORK / self.path[1:]).read_bytes(), "video/mp4")
        self.reply(404)

    def do_POST(self):
        try:
            a = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 1000)))
            ok = self.path == "/answer" and self.headers.get("Content-Type") == "application/json" and a["trial"] == done() < len(TRIALS) and a["choice"] in (1, 2)
        except (ValueError, KeyError, TypeError):
            ok = False
        if not ok:
            return self.reply(409)
        row = {"trial": a["trial"], "choice": a["choice"], "switches": int(a.get("switches", 0)), "seconds": round(float(a.get("seconds", 0)), 1), "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(ANSWERS, "a") as f:
            f.write(json.dumps(row) + "\n")
        self.reply(200, b"{}")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("http://127.0.0.1:8842", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", 8842), Handler).serve_forever()
