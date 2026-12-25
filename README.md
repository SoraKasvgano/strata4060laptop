# Qwen4-35B-A3B（可读图）在 RTX 4060 8 GB 笔记本上用 Strata 一键部署

[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red.svg)](https://github.com/the-shop/mitnc/blob/v1.1/LICENSE)

用 [Strata](https://github.com/Niko1221/Strata) 在 **8 GB 显存 + 32 GB 内存** 的笔记本上跑 Qwen4-35B-A3B（35B MoE，每个 token 激活约 3B），支持**读图**和 **128K 上下文**。

脚本会自动完成：检查电脑 → 下载 Strata → 下载权重 → 转换成 Strata 需要的格式 → 写入调优过的启动配置。双击 `run-128k.bat` 就能用。

## 适用硬件

| 项目 | 要求 | 实测机器 |
|---|---|---|
| 显卡 | NVIDIA 8 GB（RTX 4060 / 4060 Laptop / 3060 Ti / 3070 等） | RTX 4060 Laptop 8 GB |
| 驱动 | **580.65 或更新**（CUDA 13 引擎的最低要求） | 591.74 |
| 内存 | **32 GB** | 31.7 GB |
| 硬盘 | 约 **60 GB** 空闲，最好是 NVMe SSD | NVMe |
| 系统 | Windows 10 1803+ / Windows 11（需要自带的 curl.exe、tar.exe） | Windows 11 Pro |
| CPU | 无特殊要求 | i9-12900H |

不用装 Python、CUDA 或编译器，Strata 自带运行环境。

---

## 一键安装

1. 把 `runmodel.zip` 解压到一个**没有空格、不太深、剩余空间 60 GB 以上的路径**，例如 `D:\AI\runmodel`。模型文件都会下载到这个文件夹里。
2. 双击 **`install.bat`**，等它跑完。
3. 双击 **`run-128k.bat`** 启动。浏览器会自动打开 http://127.0.0.1:8080 。

`install.bat` 依次做 5 件事。每一步都会跳过已经完成的部分，所以**中断后再运行一次就能续传**，文件损坏时重跑也能修复：

| 步骤 | 内容 | 大小 |
|---|---|---|
| 1. 检查电脑 | 显卡、驱动版本、内存、磁盘空间 | — |
| 2. 下载 Strata | Control 0.1.82 + q4-lite 引擎 0.1.81（CUDA 13），来自 GitHub release v0.2.32，按 SHA-256 校验，解压到 `strata\` | 0.6 GB |
| 3. 下载权重 | `unsloth/Qwen4-35B-A3B-GGUF`：UD-IQ3_XXS 分片 1（17.2 GB）、PLE 分片 2（11.5 GB）、`mmproj-BF16.gguf` 视觉编码器（0.9 GB）。16 连接下载，可续传，按固定 SHA-256 校验 | 29.6 GB |
| 4. 准备模型 | Strata 的 setup 把权重转换成引擎需要的格式：40 层主干视图（16.7 GB）、专家 pack（0.8 GB）、MTP 草稿层（0.9 GB，从官方 BF16 权重提取，临时文件用完就删）、专家排序表 | 约 19 GB |
| 5. 写入配置 | 生成调优后的 `strata\configs\qwen4-128k.json` 和 `qwen4-64k.json` | — |

Strata 的版本是**锁定**的，就是下面「实测性能」里用的版本，所以新电脑上的速度应该和表里一致。另外 setup 在准备阶段会顺带下载 Strata 最新的 q4-lite 引擎（约 0.56 GB），放到 `%LOCALAPPDATA%\Strata\components`。启动脚本不用它，用的始终是 `strata\engine` 里锁定的 0.1.81。

### 下载慢怎么办

权重默认 `-Source auto`：Strata 会先测速，再在 Hugging Face 和 ModelScope 里选快的那个。国内网络可以指定来源，命令行里运行：

```bat
install.bat -Source hf-mirror        :: 用 hf-mirror.com 镜像
install.bat -Source modelscope       :: 用 ModelScope
install.bat -Source huggingface      :: 直连 Hugging Face
```

GitHub（Strata 本体约 0.6 GB）很慢的话，可以加一个下载代理前缀：

```bat
install.bat -GhProxy https://ghfast.top/
```

下载过程随时可以关掉，再运行一次 `install.bat` 会从断点继续。

---

## 启动和使用

| 脚本 | 上下文 | KV 放在哪里 | 启动时需要的空闲内存 |
|---|---|---|---|
| **`run-128k.bat`**（推荐） | 128K | 锁页内存（`--kv-resident 20480`） | 约 17.5 GB |
| `run-64k.bat` | 64K | 显存，按需增长（`--kv-grow`） | 约 16 GB |

两个脚本的短对话、读图速度一样，日常直接用 128K。启动大约需要 1–2 分钟（要把 13 GB 专家权重载入内存），看到浏览器页面就表示可以用了。

- 网页聊天：http://127.0.0.1:8080
- OpenAI 兼容接口：`http://127.0.0.1:8080/v1`（API key 随便填）
- Anthropic 兼容接口：`http://127.0.0.1:8080/v1/messages`

读图示例（OpenAI 格式）：

```python
import base64, requests
img = base64.b64encode(open("photo.png", "rb").read()).decode()
r = requests.post("http://127.0.0.1:8080/v1/chat/completions", json={
    "model": "qwen4-35b-a3b",
    "messages": [{"role": "user", "content": [
        {"type": "text", "text": "描述这张图片"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}}]}],
    "max_tokens": 500})
print(r.json()["choices"][0]["message"]["content"])
```

> ⚠️ **启动前先关掉占内存的程序**（LM Studio 里加载的模型、大量浏览器标签、游戏）。启动窗口第一行会显示当前空闲内存，不够时会有黄色警告。内存不够时 Strata **不会报错**，而是改成从 SSD 读专家，速度会从 60 tok/s 掉到 2 tok/s。

---

## 实测性能

测试机：RTX 4060 Laptop 8 GB / i9-12900H / 32 GB / NVMe，Strata Control 0.1.82 + q4-lite 0.1.81，temperature 0.7。每一行都是全新的对话，没有复用提示缓存。

**128K 配置（`run-128k.bat`）**

| 场景 | prefill | decode |
|---|---:|---:|
| 短对话（中文写作，约 600 token 输出） | — | 50–55 tok/s |
| 读一张图并描述（330 token，含图片编码） | 335 tok/s | 65–72 tok/s，整个请求约 7.5 秒 |
| 上下文里有 46K token（真实源码） | 1796 tok/s（26 秒读完） | 58–62 tok/s |
| 上下文里有 94K token（真实源码） | 1842 tok/s（51 秒读完） | 60.8 tok/s |

decode 会随内容波动（MTP 草稿接受率不同），同一配置跑两次可以差 ±15%。

**和优化前对比**

| | decode |
|---|---:|
| Strata 默认生成的配置（同一台机器） | **2.0 tok/s** |
| 本配置 | **50–72 tok/s** |

---

## 调优结论

所有结论都是在上面这台机器上实际启动、实际请求测出来的，测速脚本在 `scripts\bench\`。

### 1. 决定性的一项：内存预留 `STRATA_RAM_KEEP_GIB=2`

Strata 在 Windows 上默认让引擎预留 **7 GiB** 空闲内存。UD-IQ3_XXS 的专家权重有 13.2 GiB，加上 7 GiB 预留，需要 20.2 GiB 空闲内存，32 GB 的电脑一般凑不出来。这时引擎就改成**从 SSD 读专家**：一次请求读了 65 GB 硬盘，decode 只有 2 tok/s。

配置里加上 `"env": {"STRATA_RAM_KEEP_GIB": "2"}` 后，专家全部锁进内存，decode 变成 60 tok/s 左右。**这一项就是 30 倍的差别**，其余参数的影响都在误差范围内。

### 2. 128K 用 `--kv-resident 20480`，不用 `--kv-grow`

| 94K 上下文时 | prefill | decode |
|---|---:|---:|
| `--kv-grow`（KV 放显存，越长越挤占专家缓存） | 1652 tok/s | 46.7 tok/s |
| `--kv-resident 20480`（KV 放锁页内存，显存占用固定） | **1842 tok/s** | **60.8 tok/s** |

20480 是这个参数允许的最小值。调大会多占显存，专家缓存就变少。

### 3. 其他参数

| 参数 | 取值 | 说明 |
|---|---|---|
| `--prefill auto` | 自动 | 原配置是 4096，在内存不足时会被压到 256 并走 SSD；auto 让引擎按显存选分块大小（实测选到 4096） |
| `--kv int8` | int8 | KV 用 8 位，显存减半 |
| MTP `qwen4_mtp_spec` | 3 | 这个原生 IQ pack **必须**开 `--spec ≥ 2`，关掉 MTP 会启动失败。spec 2/3/4 实测差别在误差内，3 是 Strata 默认值 |
| `--vram-reserve-mib` | 512 | 加到 1088 不更快，反而少约 340 个专家槽 |
| 视觉编码器 | CPU，8 线程，最多 300 个图像 token | 不占显存，不会挤掉专家缓存；一张图编码约 1–3 秒 |
| `--pool-affinity p-cores` | 不用 | 实测没有更快 |

没有收益或者更慢、所以没采用的：只绑 P 核、加大显存预留、`--kv-grow` 跑 128K、关闭 MTP。

---

## 目录结构

```
README.md               本文件
install.bat             一键安装（可重复运行，续传 / 修复）
run-128k.bat            启动：128K 上下文（推荐）
run-64k.bat             启动：64K 上下文
scripts\
  install.ps1           安装主脚本（锁定的版本和 SHA-256 写在开头）
  make_tuned_configs.py 根据 setup 准备好的文件生成调优配置
  run.cmd               启动脚本的公共部分（检查空闲内存，启动服务）
  bench\                测速工具：bench.py（短文本 + 读图）、bench_long.py（长上下文）
--- 以下由 install.bat 生成 ---
strata\control\         Strata Control 0.1.82（自带 Python）
strata\engine\          q4-lite 引擎 0.1.81 CUDA 13（strata.exe、strata-vision.exe）
strata\install\         Strata setup 写的原始运行配置
strata\configs\         调优后的配置：qwen4-128k.json、qwen4-64k.json
strata\downloads\       Strata 安装包（可以删）
models\qwen4-35b-a3b\   权重和准备好的文件（GGUF 分片、主干视图、mmproj、MTP、专家排序表）
packs\                  专家 pack 和分词器
logs\                   引擎日志
```

生成的配置里写的是绝对路径。**整个目录挪到别的位置后，重新运行一次 `install.bat`**（不会重新下载）就会按新路径重新生成。

---

## 常见问题

**速度突然只有几 tok/s**
基本都是内存不够。打开 `logs\qwen4-128k.log`，搜 `not enough RAM for the expert arena`。搜到的话，关掉其他程序后重新启动。

**启动时提示显存不足，或者 decode 越来越慢**
日志里出现 `Below 1024 MiB Windows can move GPU memory to system RAM` 时，先关掉其他用独显的程序（浏览器硬件加速、游戏、另一个模型）。还不行的话，把配置里的 `--vram-reserve-mib 512` 改成 `1088`。

**能不能升级 Strata**
可以，但新版本没有用这套参数测过。在 `scripts\install.ps1` 开头的 `$Pins` 里换成新版本的 URL 和 SHA-256（在 GitHub release 页面能查到），重跑 `install.bat`，再用 `scripts\bench\` 复测。

**想测自己改的参数**
复制一份 `strata\configs\qwen4-128k.json`，改完以后运行：

```bat
strata\control\python\python.exe scripts\bench\bench.py 你的配置.json
strata\control\python\python.exe scripts\bench\bench_long.py 你的配置.json 50000 100000
```

结果会追加写入 `scripts\bench\results.jsonl` / `results_long.jsonl`。测之前先把正在运行的模型关掉。

**和 Strata 桌面 App 的关系**
两者互不依赖。本目录的启动脚本不经过桌面 App，所以 App 里会显示「没有加载模型」。如果两边同时开着，会争抢显存和内存，请只开一个。
