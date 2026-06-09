$ErrorActionPreference = "Stop"

Write-Host "========================================"
Write-Host "AI Voice Transcriptor - Windows Build"
Write-Host "========================================"

Write-Host "Stopping old executable process if it is still running..."

try {
    taskkill /F /IM AIVoiceTranscriptor.exe 2>$null
}
catch {
    Write-Host "No running AIVoiceTranscriptor.exe process found."
}

Start-Sleep -Seconds 2

if (-Not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    Write-Host "Virtual environment not found. Creating .venv..."
    python -m venv .venv
}

Write-Host "Activating virtual environment..."
.\.venv\Scripts\Activate.ps1

Write-Host "Upgrading pip..."
python -m pip install --upgrade pip

Write-Host "Installing runtime requirements..."
pip install -r requirements.txt

Write-Host "Installing dev/build requirements..."
pip install -r requirements-dev.txt

function Remove-Folder-With-Retry {
    param (
        [string]$Path,
        [int]$MaxRetries = 5,
        [int]$DelaySeconds = 3
    )

    if (-Not (Test-Path $Path)) {
        return
    }

    for ($i = 1; $i -le $MaxRetries; $i++) {
        try {
            Write-Host "Removing $Path ... attempt $i/$MaxRetries"
            Remove-Item -Recurse -Force $Path
            Write-Host "Removed $Path"
            return
        }
        catch {
            Write-Host "Failed to remove $Path. It may still be locked by Windows."
            Write-Host $_.Exception.Message

            if ($i -lt $MaxRetries) {
                Write-Host "Waiting $DelaySeconds seconds before retry..."
                Start-Sleep -Seconds $DelaySeconds
            }
            else {
                throw "Could not remove $Path after $MaxRetries attempts. Please close the exe, close File Explorer windows inside dist/, or restart PowerShell."
            }
        }
    }
}

Write-Host "Cleaning old build outputs..."
Remove-Folder-With-Retry -Path "build"
Remove-Folder-With-Retry -Path "dist"

Write-Host "Building executable with PyInstaller..."
pyinstaller --clean AIVoiceTranscriptor.spec

Write-Host "========================================"
Write-Host "Build completed."
Write-Host "Output:"
Write-Host "dist\AIVoiceTranscriptor\AIVoiceTranscriptor.exe"
Write-Host "========================================"