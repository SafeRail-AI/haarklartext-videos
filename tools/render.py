import json, sys, subprocess, os
from playwright.sync_api import sync_playwright

base = os.path.dirname(os.path.abspath(__file__))
words = json.load(open(os.path.join(base, "words.json")))["words"]
html = open(os.path.join(base, "anim.html"), encoding="utf-8").read().replace("__WORDS__", json.dumps(words, ensure_ascii=False))
open(os.path.join(base, "anim_built.html"), "w", encoding="utf-8").write(html)

mode = sys.argv[1]  # "preview" or "video"

def bauplan():
    """Legt die fertige Animationsseite samt eigenen Bildern/Skripten auf den Branch "bauplan" (nicht main).
    Laeuft erst nach dem Rendern, aendert nichts am Video; jeder Fehler wird ignoriert."""
    import re, shutil, tempfile, datetime, zoneinfo
    try:
        if re.search(r"sk_[0-9a-f]{20}|xi-api-key", html): return
        now = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Berlin")); name = now.strftime("%Y-%m-%d") + ("" if now.hour < 12 else "-abend")
        url = os.environ.get("BAUPLAN_REPO", "https://github.com/SafeRail-AI/haarklartext-videos"); d = tempfile.mkdtemp(); q = os.path.join(d, name); os.makedirs(q)
        shutil.copy(os.path.join(base, "anim_built.html"), os.path.join(q, "anim.html"))
        for r, _, fs in os.walk(base):
            for f in fs:
                p = os.path.join(r, f)
                if f.lower().endswith((".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".css", ".ttf", ".woff2")) and f in html and os.path.getsize(p) < 15e6:
                    z = os.path.join(q, os.path.relpath(p, base)); os.makedirs(os.path.dirname(z), exist_ok=True); shutil.copy(p, z)
        g = lambda *a: subprocess.run(["git", "-C", d, "-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", *a], check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
        g("init", "-q"); g("add", "-A"); g("commit", "-qm", "Bauplan " + name); g("push", "-q", "-f", url, "HEAD:refs/heads/bauplan/" + name)
    except Exception:
        pass
FPS = 30

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--allow-file-access-from-files"])
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    pg.goto("file://" + os.path.join(base, "anim_built.html"))
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(500)
    end = pg.evaluate("window.END")
    stage = pg.locator("#stage")
    if mode == "preview":
        os.makedirs(os.path.join(base, "prev"), exist_ok=True)
        for t in [float(x) for x in sys.argv[2:]]:
            pg.evaluate(f"render({t})")
            stage.screenshot(path=os.path.join(base, "prev", f"t{t:05.2f}.png"))
    else:
        n = int(end * FPS)
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", os.path.join(base, "video_silent.mp4")],
                              stdin=subprocess.PIPE)
        for i in range(n):
            pg.evaluate(f"render({i / FPS})")
            ff.stdin.write(stage.screenshot(type="jpeg", quality=92))
            if i % 150 == 0:
                print("frame", i, "/", n, flush=True)
        ff.stdin.close(); ff.wait()
        print("done", n)
    b.close()
bauplan()
