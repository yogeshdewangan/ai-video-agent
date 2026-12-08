$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$stage = Join-Path $PWD 'build\payload'
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item $stage -ItemType Directory -Force | Out-Null
# Use the full CPython distribution, including Tcl/Tk and standard library.
$python = (Get-Command python.exe).Source
$runtime = Split-Path $python
Copy-Item $runtime (Join-Path $stage 'runtime') -Recurse
$bundled = Join-Path $stage 'runtime\python.exe'
& $bundled -m pip install --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
foreach ($dir in @('agents','crews','flows','services','publishers','tools','assets')) {
    Copy-Item $dir $stage -Recurse
}
foreach ($file in @('desktop_app.py','studio_worker.py','batch_runner.py','config.py','models.py','llm_manager.py','main.py','check_status.py','retry_failed.py','topics.txt','requirements.txt','test_instagram_auth.py')) {
    Copy-Item $file $stage
}
New-Item (Join-Path $stage 'bin') -ItemType Directory -Force | Out-Null
foreach ($name in @('ffmpeg.exe','ffprobe.exe')) {
    Copy-Item (Get-Command $name).Source (Join-Path $stage 'bin')
}
@'
ANTHROPIC_API_KEY=
PIXABAY_API_KEY=
ELEVENLABS_API_KEY=
ELEVENLABS_VOICE_ID=
INSTAGRAM_ACCESS_TOKEN=
INSTAGRAM_USER_ID=
META_API_VERSION=
BATCH_VIDEO_DURATION=30
BATCH_INTERVAL_SECONDS=3600
AUTO_PUBLISH=false
INSTAGRAM_AUTO_PUBLISH=false
YOUTUBE_PRIVACY=private
'@ | Set-Content (Join-Path $stage '.env.example') -Encoding ascii
& $bundled -m py_compile (Join-Path $stage 'desktop_app.py') (Join-Path $stage 'studio_worker.py')
if ($LASTEXITCODE) { throw 'Python compilation failed' }
& $bundled -c "import tkinter, crewai, elevenlabs, googleapiclient, dotenv"
if ($LASTEXITCODE) { throw 'Bundled runtime import failed' }
dotnet tool install --global wix --version 5.0.2
if ($LASTEXITCODE) { throw 'WiX installation failed' }
New-Item dist -ItemType Directory -Force | Out-Null
wix build installer.wxs -arch x64 -d "Payload=$stage" -o dist/AI-Video-Studio-1.0.0-x64.msi
if ($LASTEXITCODE) { throw 'MSI build failed' }
