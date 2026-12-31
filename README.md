# C.O.D.A. Bench

C.O.D.A. Bench is a lightweight benchmarking and data collection utility for [C.O.D.A.](https://github.com/project-coda-ai/coda).

Its initial purpose is to evaluate ARBITER-272M as a potential replacement for C.O.D.A.'s existing LLM-based intent classifier, measuring classification accuracy, confidence and inference latency across different hardware configurations.

## Features

- Collect natural spoken commands using local Whisper speech recognition.
- Record and review transcriptions before saving.
- Save recordings alongside their expected intents and scenarios.
- Evaluate existing datasets against ARBITER.
- Report predicted intents, confidence scores and inference latency.
- Support CPU and NVIDIA CUDA inference.
- Load intent definitions dynamically from `intents.json`.

## Quick Start — Windows

The automated installer below prepares the complete benchmarking environment and launches C.O.D.A. Bench.

No existing Python or Git installation is required.

### What does the installer do?

When executed, the installer will:

1. Check whether Python 3.11 and Git are installed, installing missing prerequisites through Windows Package Manager (`winget`).
2. Clone the C.O.D.A. Bench repository into your user directory.
3. Check out the designated benchmark revision to ensure consistent testing between contributors.
4. Create an isolated Python virtual environment for C.O.D.A. Bench.
5. Install all Bench dependencies from `requirements.txt`.
6. Create a separate Python virtual environment for ARBITER and install its serving dependencies.
7. Detect whether an NVIDIA GPU is available.
8. Install a compatible CUDA-enabled PyTorch build where applicable, replacing incompatible CPU-only builds.
9. Verify that PyTorch can perform actual GPU computations.
10. Check Python dependency compatibility.
11. Start the local ARBITER inference server on port `8000`.
12. Verify that ARBITER has loaded the correct model and is using the intended inference device.
13. Launch C.O.D.A. Bench.
14. Stop the ARBITER server when Bench closes.

The installer can be run again over an existing installation. Existing datasets are not intentionally removed or overwritten.

### Requirements

- Windows 10 or Windows 11.
- Windows Package Manager (`winget`).
- An internet connection for downloading dependencies and model weights.
- Approximately 10 GB of available storage is recommended.
- An NVIDIA GPU with up-to-date drivers is recommended for GPU benchmarking.

CPU-only systems are supported, although inference will generally be slower.

Administrator approval may be requested when installing Python or Git.

### Installation

Close any existing C.O.D.A. Bench or ARBITER instances, open PowerShell, and paste the entire following script:

```powershell
& {
    $ErrorActionPreference = "Stop"

    function Run {
        param([string]$Exe, [string[]]$Arguments)
        & $Exe @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed: $Exe $Arguments"
        }
    }

    function Refresh-Path {
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                    [Environment]::GetEnvironmentVariable("Path", "User") + ";" +
                    $env:Path
    }

    $repo = "$HOME\coda-bench"
    $arbiterRoot = "$HOME\arbiter-coda-bench"
    $torchVersion = "2.11.0+cu128"
    $cudaIndex = "https://download.pytorch.org/whl/cu128"
    $revision = "20c6b83"

    Write-Host "`n========================================" -ForegroundColor Cyan
    Write-Host "         CODA BENCH INSTALLER" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan

    $listener = Get-NetTCPConnection `
        -LocalPort 8000 `
        -State Listen `
        -ErrorAction SilentlyContinue

    if ($listener) {
        throw "Port 8000 is occupied. Close Arbiter and Bench before continuing."
    }

    # 1. Install prerequisites
    Write-Host "`n[1/7] Checking prerequisites..." -ForegroundColor Cyan

    $python = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"

    if (!(Test-Path $python)) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $candidate = & py -3.11 -c "import sys; print(sys.executable)" 2>$null

            if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path $candidate)) {
                $python = $candidate
            }
        }
    }

    if (!(Test-Path $python)) {
        Run "winget" @(
            "install", "--id", "Python.Python.3.11", "-e",
            "--accept-package-agreements",
            "--accept-source-agreements"
        )
    }

    if (!(Get-Command git -ErrorAction SilentlyContinue)) {
        Run "winget" @(
            "install", "--id", "Git.Git", "-e",
            "--accept-package-agreements",
            "--accept-source-agreements"
        )
    }

    Refresh-Path

    if (!(Test-Path $python)) {
        $python = & py -3.11 -c "import sys; print(sys.executable)"
    }

    if (!$python -or !(Test-Path $python)) {
        throw "Python 3.11 could not be located."
    }

    $git = (Get-Command git -ErrorAction Stop).Source

    Run $python @("--version")
    Run $git @("--version")

    # 2. Download CODA Bench
    Write-Host "`n[2/7] Downloading CODA Bench..." -ForegroundColor Cyan

    if (!(Test-Path "$repo\.git")) {
        Run $git @(
            "clone",
            "https://github.com/project-coda-ai/coda-bench.git",
            $repo
        )
    }

    Set-Location $repo

    Run $git @("fetch", "origin")
    Run $git @("checkout", $revision)

    # 3. Install Bench requirements
    Write-Host "`n[3/7] Installing Bench dependencies..." -ForegroundColor Cyan

    $benchPython = "$repo\.venv\Scripts\python.exe"

    if (!(Test-Path $benchPython)) {
        Run $python @("-m", "venv", "$repo\.venv")
    }

    Run $benchPython @(
        "-m", "pip", "install", "--upgrade", "pip"
    )

    Run $benchPython @(
        "-m", "pip", "install", "-r", "$repo\requirements.txt"
    )

    # 4. Install Arbiter
    Write-Host "`n[4/7] Installing Arbiter..." -ForegroundColor Cyan

    $arbiterPython = "$arbiterRoot\.venv\Scripts\python.exe"
    $arbiterExe = "$arbiterRoot\.venv\Scripts\arbiter.exe"

    if (!(Test-Path $arbiterPython)) {
        Run $python @("-m", "venv", "$arbiterRoot\.venv")
    }

    Run $arbiterPython @(
        "-m", "pip", "install", "--upgrade", "pip"
    )

    Run $arbiterPython @(
        "-m", "pip", "install",
        "spectral-arbiter[serve]==1.1.1"
    )

    # 5. Configure GPU acceleration
    Write-Host "`n[5/7] Configuring GPU acceleration..." -ForegroundColor Cyan

    $device = "cpu"
    $nvidia = Get-Command nvidia-smi -ErrorAction SilentlyContinue

    if ($nvidia) {
        & nvidia-smi

        if ($LASTEXITCODE -ne 0) {
            throw "NVIDIA driver verification failed."
        }

        $installedTorch = & $arbiterPython -c "import torch; print(torch.__version__)"

        Write-Host "Installed PyTorch: $installedTorch"
        Write-Host "Required PyTorch:  $torchVersion"

        if ($installedTorch -ne $torchVersion) {
            Write-Host "Removing incompatible PyTorch build..." -ForegroundColor Yellow

            Run $arbiterPython @(
                "-m", "pip", "uninstall", "-y", "torch"
            )

            Write-Host "Installing CUDA 12.8 PyTorch..." -ForegroundColor Cyan

            Run $arbiterPython @(
                "-m", "pip", "install",
                "torch==$torchVersion",
                "--index-url", $cudaIndex
            )
        }
        else {
            Write-Host "Correct CUDA PyTorch already installed." -ForegroundColor Green
        }
    }
    else {
        Write-Warning "NVIDIA GPU or driver not detected. CPU mode will be used."
    }

    # 6. Verify inference device
    Write-Host "`n[6/7] Verifying inference device..." -ForegroundColor Cyan

    Run $arbiterPython @(
        "-c",
        "import torch; print('PyTorch:', torch.__version__); print('CUDA build:', torch.version.cuda); print('CUDA available:', torch.cuda.is_available())"
    )

    if ($nvidia) {
        Run $arbiterPython @(
            "-c",
            "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print('GPU:', torch.cuda.get_device_name(0)); print('GPU computation:', torch.ones(1, device='cuda')); torch.cuda.synchronize()"
        )

        $device = "cuda:0"

        Write-Host "CUDA verified successfully." -ForegroundColor Green
    }

    Run $benchPython @("-m", "pip", "check")
    Run $arbiterPython @("-m", "pip", "check")

    $env:ARBITER_DEVICE = $device
    $env:ARBITER_EXECUTABLE = $arbiterExe

    # 7. Start Arbiter and Bench
    Write-Host "`n[7/7] Starting Arbiter and CODA Bench..." -ForegroundColor Cyan
    Write-Host "Selected device: $device" -ForegroundColor Green

    $server = Start-Process `
        -FilePath $arbiterExe `
        -ArgumentList @(
            "serve",
            "--port", "8000",
            "--device", $device
        ) `
        -PassThru

    try {
        $ready = $false
        $health = $null

        Write-Host "Waiting for Arbiter to load..."

        for ($i = 0; $i -lt 300; $i++) {
            if ($server.HasExited) {
                throw "Arbiter exited unexpectedly."
            }

            try {
                $health = Invoke-RestMethod `
                    "http://127.0.0.1:8000/health" `
                    -TimeoutSec 2

                if ($health.loaded -eq $true) {
                    $ready = $true
                    break
                }
            }
            catch {
                # Server is still loading
            }

            Start-Sleep -Seconds 2
        }

        if (!$ready) {
            throw "Arbiter failed to become ready."
        }

        if ($device -like "cuda*" -and $health.device -notlike "cuda*") {
            throw "Arbiter is not using CUDA."
        }

        if ($health.model_id -ne "spectral-ai-lab/arbiter-272m") {
            throw "Arbiter loaded an unexpected model."
        }

        Write-Host "`n========================================" -ForegroundColor Green
        Write-Host "       INSTALLATION SUCCESSFUL" -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green

        $health | ConvertTo-Json -Depth 10

        Write-Host "`nLaunching CODA Bench..." -ForegroundColor Green

        Set-Location $repo
        Run $benchPython @("main.py")
    }
    finally {
        if (!$server.HasExited) {
            & taskkill.exe /PID $server.Id /T /F
        }
    }
}
```

The first installation may take several minutes, depending on your internet connection. Subsequent runs will reuse existing environments and downloaded dependencies where possible.

### Installation locations

| Component                 | Location                                 |
| ------------------------- | ---------------------------------------- |
| C.O.D.A. Bench            | `%USERPROFILE%\coda-bench`               |
| Bench virtual environment | `%USERPROFILE%\coda-bench\.venv`         |
| ARBITER environment       | `%USERPROFILE%\arbiter-coda-bench\.venv` |
| Recorded datasets         | `%USERPROFILE%\coda-bench\datasets`      |
| ARBITER API               | `http://localhost:8000`                  |

Downloaded model weights may also be stored in the Hugging Face cache.

Python packages are installed into isolated virtual environments rather than the global Python installation.

## Launching Bench Again

After installation, C.O.D.A. Bench can be launched without running the full installer again.

### NVIDIA GPU

```powershell
Set-Location "$HOME\coda-bench"
$env:ARBITER_DEVICE = "cuda:0"
$env:ARBITER_EXECUTABLE = "$HOME\arbiter-coda-bench\.venv\Scripts\arbiter.exe"
& ".\.venv\Scripts\python.exe" main.py
```

### CPU

```powershell
Set-Location "$HOME\coda-bench"
$env:ARBITER_DEVICE = "cpu"
$env:ARBITER_EXECUTABLE = "$HOME\arbiter-coda-bench\.venv\Scripts\arbiter.exe"
& ".\.venv\Scripts\python.exe" main.py
```

Bench will attempt to start ARBITER automatically if a compatible server is not already running.

Close any existing ARBITER server before switching inference devices.

## Using C.O.D.A. Bench

Bench provides a terminal-based menu for collecting and evaluating intent classification datasets.

| Option        | Description                                             |
| ------------- | ------------------------------------------------------- |
| Select intent | Choose an intent and record natural spoken commands.    |
| Continue      | Continue collecting recordings for the previous intent. |
| Preview       | Inspect existing recordings.                            |
| Evaluate      | Evaluate a saved dataset against ARBITER.               |
| Quit          | Exit the application.                                   |

Some collection and evaluation functionality remains under active development.

### Collecting recordings

When collecting recordings, respond naturally to the presented scenario rather than attempting to match the intent description word for word.

Natural variation, speech recognition errors, conversational phrasing and different accents are valuable when evaluating real-world classifier performance.

### Evaluating datasets

The evaluation process reports:

- Input transcription.
- Expected intent.
- Predicted intent.
- Classification confidence.
- Inference latency in milliseconds.

The current development evaluator may process only a subset of the selected dataset.

Confidence scores should not be interpreted as guaranteed probabilities of correctness.

## Contributing Benchmark Results

When sharing benchmark results, please include the following information:

- CPU model.
- GPU model and VRAM, if applicable.
- Installed system RAM.
- Operating system.
- CPU or CUDA inference mode.
- PyTorch version.
- Number of intent criteria.
- Benchmark dataset used.
- Complete evaluation output.

Please distinguish cold-start results from subsequent warm inference results where possible.

## Troubleshooting

### CUDA is unavailable

The default PyTorch package may not include CUDA support.

The automated installer explicitly installs `torch==2.11.0+cu128` on detected NVIDIA systems. This configuration has been used successfully with RTX 3060-series hardware.

If CUDA verification fails, check that your NVIDIA drivers are installed and up to date.

The installer deliberately stops on GPU verification failures rather than silently producing CPU benchmark results.

CUDA configuration for ARBITER is separate from Whisper's GPU configuration.

### Port 8000 is occupied

Close any existing ARBITER server or Bench instance before running the installer again.

### PowerShell execution policy

The installer invokes Python and ARBITER executables directly, avoiding the need to activate virtual environments or change PowerShell's execution policy.

### Detached HEAD

Git may report that the repository is in a detached HEAD state.

This is intentional. The installer uses a fixed repository revision to maintain consistency between benchmark participants.

## Project Status

C.O.D.A. Bench is currently an experimental development utility supporting the development of C.O.D.A. v1.6.

ARBITER is the initial classifier under evaluation. Future development may introduce additional classification backends, semantic routing approaches and argument extraction benchmarks.

Benchmark results should be treated as preliminary until evaluated across sufficiently diverse datasets and hardware configurations.

## Related Projects

- [C.O.D.A.](https://github.com/project-coda-ai/coda)
- [C.O.D.A. Bench](https://github.com/project-coda-ai/coda-bench)
- [ARBITER-272M](https://huggingface.co/spectral-ai-lab/arbiter-272m)
- [PyTorch](https://pytorch.org/)
- [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)
