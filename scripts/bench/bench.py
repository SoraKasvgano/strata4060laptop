"""Benchmark one Strata Qwen4 config: start server.py, run a text and an image request, parse the engine log, stop.

usage: python bench.py CONFIG.json [--port 18080] [--keep]
Prints one JSON line with the measured numbers and appends it to results.jsonl next to this script.
"""
import base64, json, os, re, subprocess, sys, time
from pathlib import Path

import requests

CONTROL = Path(__file__).resolve().parents[2] / "strata" / "control"   # the one install.bat unpacks; a config's "cwd" wins
PY = CONTROL / "python" / "python.exe"
HERE = Path(__file__).resolve().parent

TEXT_PROMPT = ("请用中文写一篇大约 600 字的短文，介绍混合专家（MoE）模型的工作原理、"
               "优点和在消费级显卡上部署时遇到的主要困难。直接写正文。")
IMAGE_PROMPT = "请详细描述这张图片里有什么：形状、颜色、文字和它们的位置。"

LINE = re.compile(r"strata serve: prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms \(([\d.]+) tok/s\), "
                  r"(\d+) generated in (\d+) ms \(([\d.]+) tok/s\), drafts accepted (\d+) of (\d+)")
HIT = re.compile(r"decode expert cache hit rate: ([\d.]+)%")


def chat(port, content, max_tokens):
    body = {"model": "local", "messages": [{"role": "user", "content": content}], "max_tokens": max_tokens,
            "temperature": 0.7, "stream": False,
            "chat_template_kwargs": {"enable_thinking": False}}
    t = time.time()
    r = requests.post(f"http://127.0.0.1:{port}/v1/chat/completions", json=body, timeout=1800)
    r.raise_for_status()
    j = r.json()
    return time.time() - t, j.get("usage", {}), (j["choices"][0]["message"].get("content") or "")[:120]


def main():
    cfg_path = Path(sys.argv[1]).resolve()
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 18080
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    global CONTROL, PY
    CONTROL = Path(cfg.get("cwd") or CONTROL); PY = CONTROL / "python" / "python.exe"
    log = Path(cfg["log"])
    start_off = log.stat().st_size if log.exists() else 0
    out = open(HERE / (cfg_path.stem + ".stdout.txt"), "w", encoding="utf-8", errors="replace")
    t0 = time.time()
    proc = subprocess.Popen([str(PY), str(CONTROL / "serve" / "server.py"), "--engine", "strata", "--config", str(cfg_path),
                             "--port", str(port)], cwd=str(CONTROL), stdout=out, stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    res = {"config": cfg_path.stem}
    try:
        while True:
            if proc.poll() is not None:
                raise SystemExit(f"server exited with {proc.returncode}; see {out.name}")
            try:
                h = requests.get(f"http://127.0.0.1:{port}/health", timeout=3).json()
                if h.get("loaded"):
                    break
            except requests.RequestException:
                pass
            if time.time() - t0 > 1500:
                raise SystemExit("timeout waiting for load")
            time.sleep(3)
        res["load_s"] = round(time.time() - t0, 1)
        chat(port, "你好，用一句话介绍你自己。", 48)                      # warm-up
        res["text_wall_s"], u, res["text_head"] = chat(port, TEXT_PROMPT, 700)
        img = base64.b64encode((HERE / "test.png").read_bytes()).decode()
        res["img_wall_s"], u2, res["img_head"] = chat(port, [{"type": "text", "text": IMAGE_PROMPT},
                                                            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}}], 300)
        res["text_wall_s"] = round(res["text_wall_s"], 1)
        res["img_wall_s"] = round(res["img_wall_s"], 1)
    finally:
        if "--keep" not in sys.argv:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            time.sleep(5)
    text = log.read_text(encoding="utf-8", errors="replace")[start_off:] if log.exists() else ""
    reqs = [m.groups() for m in LINE.finditer(text)]
    hits = HIT.findall(text)
    names = ["warmup", "text", "image"]
    for i, g in enumerate(reqs[-3:]):
        n = names[i] if len(reqs) >= 3 else f"r{i}"
        res[n] = {"prompt_tok": int(g[0]), "prefill_tps": float(g[4]), "gen_tok": int(g[5]),
                  "decode_tps": float(g[7]), "drafts": f"{g[8]}/{g[9]}"}
    if hits:
        res["hit_rates"] = hits[-3:]
    for key in ("expert arena", "not enough RAM for the expert arena", "expert cache auto", "VRAM free with everything loaded"):
        m = [l for l in text.splitlines() if key in l]
        if m:
            res.setdefault("notes", []).append(m[-1][:220])
    line = json.dumps(res, ensure_ascii=False)
    print(line)
    with open(HERE / "results.jsonl", "a", encoding="utf-8") as f:
        f.write(line + "\n")


if __name__ == "__main__":
    main()
