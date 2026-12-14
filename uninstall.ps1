$ErrorActionPreference = "Stop"
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 "$PSScriptRoot/install.py" --uninstall
} else {
    & python "$PSScriptRoot/install.py" --uninstall
}
exit $LASTEXITCODE
