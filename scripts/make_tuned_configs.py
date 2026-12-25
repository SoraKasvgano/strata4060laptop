"""Write the tuned Qwen4 UD-IQ3_XXS + vision run configs (64K and 128K) for RTX 4060 8 GB + 32 GB RAM laptops.

usage: python make_tuned_configs.py ROOT

Reads the run config Strata's setup wrote (ROOT/strata/install/strata-qwen4-35b-a3b-ud-iq3_xxs.json) for the prepared
file paths, and writes ROOT/strata/configs/qwen4-64k.json and qwen4-128k.json that run on the pinned engine in
ROOT/strata/engine with the measured settings (see README.md, "调优结论").
"""
import json
import sys
from pathlib import Path

FLAGS_FROM_SETUP = ("--pack", "--native", "--native-dense-gguf", "--ple-gguf", "--expert-profile")

# measured 2026-12-25 on RTX 4060 Laptop 8 GB / i9-12900H / 32 GB (README.md)
COMMON = ["--expert-cache", "auto", "--kv", "int8", "--vision", "--prefill", "auto"]
CONTEXTS = {
    "qwen4-64k": ["--max-context", "65536", "--kv-grow", "--vram-reserve-mib", "512"],
    "qwen4-128k": ["--max-context", "131072", "--kv-resident", "20480", "--vram-reserve-mib", "512"],
}
RAM_KEEP_GIB = "2"      # Strata's Windows default (7) leaves the 13.2 GiB expert arena out of RAM -> experts read from SSD, 2 tok/s
MTP_SPEC = 3            # the native IQ pack needs --spec >= 2; 2/3/4 measured within noise, 3 = Strata's default
VISION_THREADS = 8
VISION_MAX_TOKENS = 300


def flag(args, name):
    try:
        return args[args.index(name) + 1]
    except (ValueError, IndexError):
        return None


def find_setup_config(install: Path) -> Path:
    exact = install / "strata-qwen4-35b-a3b-ud-iq3_xxs.json"
    if exact.is_file():
        return exact
    found = sorted(p for p in install.glob("strata-qwen4*iq3_xxs*.json") if p.suffix == ".json")
    if not found:
        raise SystemExit(f"setup's run config not found in {install}: run install.bat first")
    return found[0]


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
    strata = root / "strata"
    control, engine = strata / "control", strata / "engine"
    src = find_setup_config(strata / "install")
    cfg = json.loads(src.read_text(encoding="utf-8"))
    args = [str(a) for a in cfg.get("args") or []]

    model_args = []
    for name in FLAGS_FROM_SETUP:
        value = flag(args, name)
        if not value:
            raise SystemExit(f"{src} has no {name}: the setup did not finish preparing the model")
        if not Path(value).exists():
            raise SystemExit(f"{name} {value} does not exist: rerun install.bat")
        model_args += [name, value]

    vision = cfg.get("vision") or {}
    mmproj, vmodel = vision.get("mmproj"), vision.get("model") or flag(args, "--native")
    mtp = cfg.get("qwen4_mtp")
    for what, p in (("mmproj (vision)", mmproj), ("MTP draft layer", mtp), ("tokenizer", cfg.get("tokenizer"))):
        if not p or not Path(p).exists():
            raise SystemExit(f"{what} missing in {src} ({p}): rerun install.bat")
    for exe in ("strata.exe", "strata-vision.exe"):
        if not (engine / exe).is_file():
            raise SystemExit(f"{engine / exe} missing: rerun install.bat")

    out_dir = strata / "configs"
    out_dir.mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(exist_ok=True)
    for name, tail in CONTEXTS.items():
        tuned = {
            "exe": str(engine / "strata.exe"),
            "args": model_args + COMMON + tail,
            "cwd": str(control),
            "tokenizer": cfg["tokenizer"],
            "model_name": cfg.get("model_name") or "qwen4-35b-a3b-ud-iq3_xxs",
            "arch": cfg.get("arch") or "qwen4exp_q4_lite",
            "log": str(root / "logs" / f"{name}.log"),
            "lib_dirs": [],
            "port": 8080,
            "drafting": "off",
            "effort": cfg.get("effort") or "high",
            "thinking": cfg.get("thinking") or "on",
            "env": {"STRATA_RAM_KEEP_GIB": RAM_KEEP_GIB},
            "vision": {"exe": str(engine / "strata-vision.exe"), "mmproj": mmproj, "model": vmodel,
                       "gpu": False, "max_tokens": VISION_MAX_TOKENS, "threads": VISION_THREADS},
            "qwen4_mtp": mtp,
            "qwen4_mtp_mode": "auto",
            "qwen4_mtp_spec": MTP_SPEC,
            "gpu": 0,
            "gpus_asked": True,
            "shape_title": cfg.get("shape_title") or "Qwen Qwen4-35B-A3B",
            "state_epoch": 1,
        }
        path = out_dir / f"{name}.json"
        path.write_text(json.dumps(tuned, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
