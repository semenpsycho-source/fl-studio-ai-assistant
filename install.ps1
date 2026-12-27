param(
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcutPath = Join-Path $desktop "FL Studio AI Репетитор.lnk"
$venvPythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$venvPython = Join-Path $root ".venv\Scripts\python.exe"

function Write-Step([string]$Text) { Write-Host ""; Write-Host "== $Text ==" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "OK: $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "!! $Text" -ForegroundColor Yellow }
function Write-Fail([string]$Text) { Write-Host "ERROR: $Text" -ForegroundColor Red }

Write-Host "FL Studio AI Репетитор — установка" -ForegroundColor Cyan
Write-Host "Папка: $root"

Write-Step "1. Проверка Python"
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Warn "Python не найден."
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        Write-Host "Установка Python 3.11 через winget..."
        & winget install --id Python.Python.3.11 -e --accept-source-agreements --accept-package-agreements
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
        $python = Get-Command python -ErrorAction SilentlyContinue
    }
    if (-not $python) {
        Write-Fail "Python не установлен. Установи Python 3.10+ с https://www.python.org/downloads/ (галочка Add python.exe to PATH) и запусти install.ps1 снова."
        Read-Host "Нажми Enter для выхода"
        exit 1
    }
}
$pyVer = (& python --version) -replace '^Python ', ''
if ([version]$pyVer -lt [version]"3.10") {
    Write-Fail "Нужен Python 3.10 или новее. Сейчас: $pyVer."
    Read-Host "Нажми Enter для выхода"
    exit 1
}
Write-Ok "Python $pyVer"

Write-Step "2. Виртуальное окружение"
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "Создание .venv..."
    & python -m venv (Join-Path $root ".venv")
    if ($LASTEXITCODE -ne 0) {
        Write-Fail "Не удалось создать .venv."
        Read-Host "Нажми Enter для выхода"
        exit 1
    }
}
Write-Ok "venv готов"

Write-Step "3. Установка зависимостей из requirements.txt"
& $venvPython -m pip install --upgrade pip 2>$null | Out-Null
& $venvPython -m pip install -r (Join-Path $root "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    Write-Fail "Установка зависимостей не удалась."
    Read-Host "Нажми Enter для выхода"
    exit 1
}
Write-Ok "Зависимости установлены"

Write-Step "4. Ollama и модель (пропускаем, если уже установлены)"
$ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollamaCmd) {
    # try common path
    $ollamaPath = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path -LiteralPath $ollamaPath) { $ollamaCmd = Get-Item $ollamaPath }
}
if (-not $ollamaCmd) {
    Write-Warn "Ollama не найдена. Установка через winget..."
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        & winget install --id Ollama.Ollama -e --accept-source-agreements --accept-package-agreements
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
        $ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
    }
}
if ($ollamaCmd) {
    Write-Ok "Ollama установлена"
    # check model
    $modelName = "qwen3-vl:8b-instruct"
    $models = & ollama list 2>$null
    if ($models -match $modelName) {
        Write-Ok "Модель $modelName уже есть — пропускаем загрузку"
    } else {
        Write-Host "Загрузка модели $modelName (может занять время)..."
        & ollama pull $modelName
        if ($LASTEXITCODE -ne 0) { Write-Warn "Не удалось загрузить модель. Запусти 'ollama pull $modelName' вручную." }
        else { Write-Ok "Модель загружена" }
    }
} else {
    Write-Warn "Ollama не установлена. Установи с https://ollama.com и выполни 'ollama pull qwen3-vl:8b-instruct'."
}

Write-Step "5. Ярлык на рабочем столе (без консоли)"
if (-not (Test-Path -LiteralPath $venvPythonw)) {
    Write-Fail "Не найден pythonw.exe в .venv."
    Read-Host "Нажми Enter для выхода"
    exit 1
}
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $venvPythonw
$shortcut.Arguments = "`"assistant.py`""
$shortcut.WorkingDirectory = $root
$shortcut.Description = "FL Studio AI Репетитор"
$shortcut.IconLocation = "$root\assets\icon.ico"
$shortcut.Save()
Write-Ok "Ярлык: $shortcutPath"

if (-not $NoLaunch) {
    Write-Step "5. Запуск"
    Start-Process -FilePath $venvPythonw -ArgumentList "assistant.py" -WorkingDirectory $root
    Write-Ok "Приложение запущено"
}
else {
    Write-Host ""
    Write-Host "Запуск: дважды щёлкни ярлык FL Studio AI Репетитор на рабочем столе." -ForegroundColor Green
}

Write-Host ""
Write-Host "Готово. Модель Ollama подключается отдельно (см. README)." -ForegroundColor Green
Write-Host "Для работы с экраном нужна запущенная Ollama и модель qwen3-vl:8b-instruct." -ForegroundColor Green
