$ErrorActionPreference = "Stop"
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 "$PSScriptRoot/install.py"
} else {
    & python "$PSScriptRoot/install.py"
}
exit $LASTEXITCODE
