# Qwen4-35B-A3B (UD-IQ3_XXS + vision) on Strata - one-click install for RTX 4060 8 GB + 32 GB RAM laptops.
# Run through install.bat. Every step is skipped when it is already done, so rerunning it resumes / repairs.
param(
    [ValidateSet("auto", "huggingface", "modelscope", "hf-mirror")]
    [string]$Source = "auto",
    [string]$GhProxy = "",          # optional prefix for GitHub downloads, e.g. https://ghfast.top/
    [switch]$SkipChecks
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Strata = Join-Path $Root "strata"
$Downloads = Join-Path $Strata "downloads"
$Control = Join-Path $Strata "control"
$Engine = Join-Path $Strata "engine"
$Install = Join-Path $Strata "install"

# ---- pinned, tested versions (Strata release v0.2.32) ----
$Pins = @{
    control = @{
        version = "0.1.82"
        file    = "strata-control-0.1.82-windows-x86_64.zip"
        url     = "https://github.com/Niko1221/Strata/releases/download/v0.2.32/strata-control-0.1.82-windows-x86_64.zip"
        sha256  = "31a75738cb7ec5e8c2d9c4a82d8bbfa553a66edc0e58296b18787b66cbb78fde"
        size    = 63794388
    }
    engine  = @{
        version = "0.1.81"
        file    = "strata-q4-lite-0.1.81-windows-x86_64-cuda-cuda13.tar.gz"
        url     = "https://github.com/Niko1221/Strata/releases/download/v0.2.32/strata-q4-lite-0.1.81-windows-x86_64-cuda-cuda13.tar.gz"
        sha256  = "d2735355a69d77e145a6a6109ccf5323097e9350bc5b2a1cfee4fe9ca4056e0b"
        size    = 532192509
    }
}
$MinDriver = [version]"580.65"      # the CUDA 13 engine's minimum NVIDIA driver
$NeedDiskGB = 60
$Curl = Join-Path $env:SystemRoot "System32\curl.exe"   # Windows' own tools (Git's GNU tar on PATH cannot read .zip)
$Tar = Join-Path $env:SystemRoot "System32\tar.exe"

function Step($n, $text) { Write-Host ""; Write-Host "==== [$n/5] $text ====" -ForegroundColor Cyan }
function Ok($text) { Write-Host "  [OK] $text" -ForegroundColor Green }
function Warn($text) { Write-Host "  [!!] $text" -ForegroundColor Yellow }
function Fail($text) { Write-Host ""; Write-Host "  [失败] $text" -ForegroundColor Red; exit 1 }

Write-Host "Qwen4-35B-A3B + Strata 一键安装    目录: $Root"
if ($Root -match "\s") { Warn "目录路径里有空格，建议放到没有空格的路径（例如 D:\AI\strata）" }

# ---------------------------------------------------------------- 1. checks
Step 1 "检查电脑"
if (-not $SkipChecks) {
    $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if (-not $smi) { Fail "找不到 nvidia-smi：请先安装 NVIDIA 显卡驱动（$MinDriver 或更新）" }
    $gpu = (& nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits | Select-Object -First 1).Split(",") | ForEach-Object { $_.Trim() }
    Ok "显卡 $($gpu[0])，显存 $($gpu[1]) MiB，驱动 $($gpu[2])"
    if ([version]$gpu[2] -lt $MinDriver) { Fail "驱动 $($gpu[2]) 太旧，CUDA 13 引擎需要 $MinDriver 或更新，请先升级驱动" }
    if ([int]$gpu[1] -lt 7500) { Warn "显存小于 8 GB，这套参数是按 8 GB 调的，可能跑不起来" }
    if ([int]$gpu[1] -gt 9000) { Warn "显存大于 8 GB：能跑，但这套参数是按 8 GB 调的，没发挥出你的显卡" }

    $os = Get-CimInstance Win32_OperatingSystem
    $ramGB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
    $freeGB = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
    Ok "内存 $ramGB GB（当前空闲 $freeGB GB）"
    if ($ramGB -lt 30) { Warn "内存小于 32 GB：专家权重放不进内存，会退回从 SSD 读取，速度只有几 tok/s" }

    $drive = (Get-Item $Root).PSDrive
    $diskGB = [math]::Round($drive.Free / 1GB, 1)
    Ok "$($drive.Name): 盘剩余 $diskGB GB"
    if ($diskGB -lt $NeedDiskGB) {
        $haveModel = Test-Path (Join-Path $Root "models\qwen4-35b-a3b\trunk40-UD-IQ3_XXS.gguf")
        if (-not $haveModel) { Fail "磁盘空间不够：需要约 $NeedDiskGB GB（权重 30 GB + 准备文件 19 GB + Strata），现在只剩 $diskGB GB" }
    }
    foreach ($tool in $Curl, $Tar) {
        if (-not (Test-Path $tool)) { Fail "系统缺少 $tool（Windows 10 1803 以上自带）" }
    }
} else { Warn "跳过检查 (-SkipChecks)" }

# ---------------------------------------------------------------- helpers
function Get-Pinned($pin) {
    New-Item -ItemType Directory -Force $Downloads | Out-Null
    $dest = Join-Path $Downloads $pin.file
    for ($try = 1; $try -le 3; $try++) {
        if ((Test-Path $dest) -and ((Get-Item $dest).Length -eq $pin.size)) {
            $hash = (Get-FileHash $dest -Algorithm SHA256).Hash.ToLower()
            if ($hash -eq $pin.sha256) { Ok "$($pin.file) 校验通过"; return $dest }
            Warn "$($pin.file) 校验失败，重新下载"
            Remove-Item $dest -Force
        }
        $url = $GhProxy + $pin.url
        Write-Host "  下载 $($pin.file) ($([math]::Round($pin.size / 1MB)) MB) ..."
        & $Curl -L --fail --retry 5 --retry-delay 3 --connect-timeout 30 -C - -o $dest $url
        if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 33) { Warn "curl 退出码 $LASTEXITCODE，重试（GitHub 慢可加 -GhProxy，见 README）" }
    }
    Fail "下载 $($pin.file) 失败。重新运行 install.bat 会断点续传"
}

function Expand-Pinned($archive, $dir, $marker, $version) {
    $stamp = Join-Path $dir ".pinned-version"
    if ((Test-Path $stamp) -and ((Get-Content $stamp -Raw).Trim() -eq $version) -and (Test-Path (Join-Path $dir $marker))) {
        Ok "$dir 已是 $version"; return
    }
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
    New-Item -ItemType Directory -Force $dir | Out-Null
    & $Tar -xf $archive -C $dir
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path (Join-Path $dir $marker))) { Fail "解压 $archive 失败" }
    Set-Content -Path $stamp -Value $version -Encoding ascii
    Ok "已解压到 $dir"
}

# ---------------------------------------------------------------- 2. Strata
Step 2 "下载 Strata（Control $($Pins.control.version) + q4-lite 引擎 $($Pins.engine.version) CUDA 13，已锁定实测版本）"
$zip = Get-Pinned $Pins.control
$tgz = Get-Pinned $Pins.engine
Expand-Pinned $zip $Control "setup.py" $Pins.control.version
Expand-Pinned $tgz $Engine "strata.exe" $Pins.engine.version
$Py = Join-Path $Control "python\python.exe"
if (-not (Test-Path $Py)) { Fail "Control 里没有自带的 Python：$Py" }

# ---------------------------------------------------------------- 3+4. weights + prepare
Step 3 "下载权重并为 Strata 准备（约 30 GB 下载 + 19 GB 准备；可断点续传，重跑会跳过已完成的部分）"
Write-Host "  文件：unsloth/Qwen4-35B-A3B-GGUF UD-IQ3_XXS 分片1 (17.2 GB) + PLE 分片2 (11.5 GB) + mmproj-BF16 视觉 (0.9 GB)，"
Write-Host "        以及 MTP 草稿层（从官方 BF16 权重提取，用完即删）。全部按固定 SHA-256 校验。"
New-Item -ItemType Directory -Force $Install | Out-Null
$env:STRATA_CONTROL_INSTALL = "1"
$env:STRATA_INSTALL_DIR = $Install
$env:PYTHONUTF8 = "1"
$env:PYTHONNOUSERSITE = "1"
$env:PYTHONUNBUFFERED = "1"
$setupArgs = @("setup.py", "--setup",
    "--family", "qwen4-35b-a3b", "--model", "UD-IQ3_XXS",
    "--vision", "cpu", "--context", "131072", "--kv", "int8", "--mtp", "on",
    "--gpu", "0", "--data-dir", $Root, "--set-default-data-dir",
    "--no-browser", "--yes", "--no-start")
if ($Source -eq "hf-mirror") {
    $env:HF_ENDPOINT = "https://hf-mirror.com"
    $setupArgs += @("--source", "huggingface")
    Ok "权重来源：hf-mirror.com"
} else {
    $setupArgs += @("--source", $Source)
    Ok "权重来源：$Source（auto = Strata 自动测速选 Hugging Face / ModelScope）"
}
Push-Location $Control
try {
    & $Py @setupArgs
    $code = $LASTEXITCODE
} finally { Pop-Location }
if ($code -ne 0) { Fail "Strata setup 退出码 $code。网络中断的话直接重新运行 install.bat 即可续传；下载太慢见 README 的「下载慢」" }
Ok "权重已下载并准备好"

# ---------------------------------------------------------------- 5. tuned configs
Step 5 "生成调优后的启动配置（64K / 128K）"
& $Py -I (Join-Path $PSScriptRoot "make_tuned_configs.py") $Root
if ($LASTEXITCODE -ne 0) { Fail "生成配置失败（见上面的提示）" }

Write-Host ""
Write-Host "==== 安装完成 ====" -ForegroundColor Green
Write-Host "  启动（推荐，128K 上下文）：双击 run-128k.bat"
Write-Host "  启动（64K 上下文）：      双击 run-64k.bat"
Write-Host "  启动后浏览器打开 http://127.0.0.1:8080 ，OpenAI 兼容接口：http://127.0.0.1:8080/v1"
Write-Host "  启动前请关闭占内存的程序（需要约 17-18 GB 空闲内存）"
