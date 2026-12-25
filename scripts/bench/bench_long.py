"""Long-context benchmark: start server.py with CONFIG, run short text + image, then prompts filled to each target token count.

usage: python bench_long.py CONFIG.json 50000 100000
Each long prompt is a fresh conversation (no reuse) made of real source code, followed by a question.
Appends one JSON line per config to results_long.jsonl.
"""
import base64, json, re, subprocess, sys, time
from pathlib import Path

import requests

CONTROL = Path(__file__).resolve().parents[2] / "strata" / "control"   # the one install.bat unpacks; a config's "cwd" wins
PY = CONTROL / "python" / "python.exe"
HERE = Path(__file__).resolve().parent
PORT = 18080
SRC = ""   # long-prompt filler: the Control's setup.py (real source code), read in main()
LINE = re.compile(r"strata serve: prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms \(([\d.]+) tok/s\), "
                  r"(\d+) generated in (\d+) ms \(([\d.]+) tok/s\), drafts accepted (\d+) of (\d+)")


def chat(content, max_tokens):
    body = {"model": "local", "messages": [{"role": "user", "content": content}], "max_tokens": max_tokens,
            "temperature": 0.7, "stream": False, "chat_template_kwargs": {"enable_thinking": False}}
    t = time.time()
    r = requests.post(f"http://127.0.0.1:{PORT}/v1/chat/completions", json=body, timeout=3600)
    r.raise_for_status()
    return round(time.time() - t, 1)


def main():
    cfg_path = Path(sys.argv[1]).resolve()
    targets = [int(x) for x in sys.argv[2:]]
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    global CONTROL, PY, SRC
    CONTROL = Path(cfg.get("cwd") or CONTROL); PY = CONTROL / "python" / "python.exe"
    SRC = (CONTROL / "setup.py").read_text(encoding="utf-8", errors="replace")
    log = Path(cfg["log"])
    off = log.stat().st_size if log.exists() else 0
    out = open(HERE / (cfg_path.stem + ".stdout.txt"), "w", encoding="utf-8", errors="replace")
    t0 = time.time()
    proc = subprocess.Popen([str(PY), str(CONTROL / "serve" / "server.py"), "--engine", "strata", "--config", str(cfg_path),
                             "--port", str(PORT)], cwd=str(CONTROL), stdout=out, stderr=subprocess.STDOUT)
    res = {"config": cfg_path.stem, "runs": []}
    labels = []
    try:
        while True:
            if proc.poll() is not None:
                raise SystemExit(f"server exited {proc.returncode}; see {out.name}")
            try:
                if requests.get(f"http://127.0.0.1:{PORT}/health", timeout=3).json().get("loaded"):
                    break
            except requests.RequestException:
                pass
            time.sleep(3)
        res["load_s"] = round(time.time() - t0, 1)
        chat("你好，用一句话介绍你自己。", 48); labels.append("warmup")
        chat("请用中文写一篇大约 600 字的短文，介绍混合专家（MoE）模型的工作原理。直接写正文。", 700); labels.append("short_text")
        img = base64.b64encode((HERE / "test.png").read_bytes()).decode()
        chat([{"type": "text", "text": "请详细描述这张图片。"},
              {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}}], 300); labels.append("image")
        for n in targets:
            chars = int(n * 3.3)                      # ~3.3 chars per token for this Python source
            start = (n * 7) % max(1, len(SRC) - chars)  # a different slice each time: no prompt-cache reuse
            doc = SRC[start:start + chars]
            q = ("下面是一个 Python 项目的部分源码。\n```python\n" + doc + "\n```\n"
                 "请用中文概括这段代码主要实现了哪些功能，分点列出，大约 300 字。")
            res.setdefault("wall", {})[str(n)] = chat(q, 400); labels.append(f"long_{n}")
    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        time.sleep(5)
    text = log.read_text(encoding="utf-8", errors="replace")[off:] if log.exists() else ""
    reqs = LINE.findall(text)
    for lab, g in zip(labels, reqs):
        res["runs"].append({"what": lab, "prompt_tok": int(g[0]), "prefill_tps": float(g[4]), "gen_tok": int(g[5]),
                            "decode_tps": float(g[7]), "drafts": f"{g[8]}/{g[9]}"})
    for key in ("expert cache auto", "free with everything", "KV streaming:", "kv-grow", "elastic: KV", "not enough RAM"):
        m = [l for l in text.splitlines() if key in l]
        if m:
            res.setdefault("notes", []).append(m[0][:200])
    line = json.dumps(res, ensure_ascii=False)
    print(line)
    with open(HERE / "results_long.jsonl", "a", encoding="utf-8") as f:
        f.write(line + "\n")


if __name__ == "__main__":
    main()
