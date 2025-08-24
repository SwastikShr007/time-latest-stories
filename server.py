
import json
import re
import sys
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from html import unescape

BASE_URL = "https://time.com"

# fetch homepage 
def fetch_homepage():
    req = Request(BASE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="ignore")


# strip tags 
def clean(txt):
    t = re.sub(r"<[^>]+>", " ", txt, flags=re.S)
    t = unescape(t)
    return " ".join(t.split())



def fix_link(href):
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        return BASE_URL + href
    return href


# main extraction function
def extract(html, limit=6):
    out = []
    seen = set()

    def grab(snippet):
        nonlocal out, seen
        for href, inner in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', snippet, flags=re.I | re.S):
            title = clean(inner)
            url = fix_link(href)
            if not title or len(title) < 4:
                continue
            if "latest stories" in title.lower() or "view all" in title.lower():
                continue
            if url in seen:
                continue
            seen.add(url)
            out.append({"title": title, "link": url})
            if len(out) >= limit:
                break

    
    idx = html.lower().find("latest stories")
    if idx != -1:
        grab(html[idx: idx + 25000])

    
    if len(out) < limit:
        for href, inner in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, flags=re.I | re.S):
            if not re.search(r"/\d{5,}/", href):
                continue
            t = clean(inner)
            if not t:
                continue
            u = fix_link(href)
            if u in seen:
                continue
            seen.add(u)
            out.append({"title": t, "link": u})
            if len(out) >= limit:
                break

    return out[:limit]


def latest_stories():
    try:
        page = fetch_homepage()
        return extract(page, 6)
    except Exception as e:
        return [{"error": str(e)}]


class MyHandler(BaseHTTPRequestHandler):
    def _send(self, data, code=200):
        body = json.dumps(data, indent=2, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/getTimeStories"):
            data = latest_stories()
            self._send(data)
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 not found")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    httpd = HTTPServer(("0.0.0.0", port), MyHandler)
    print("server running at http://localhost:%d" % port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
