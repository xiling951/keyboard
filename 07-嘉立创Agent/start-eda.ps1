#Requires -Version 5.1
[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$base=Split-Path -Parent $PSScriptRoot
$py=Join-Path $base '_work\sgl\toolpy\Scripts\python.exe'
$exe=Join-Path $env:LOCALAPPDATA 'SG12L-build\LCEDA-4.1.128\app\lceda-pro.exe'
if($env:LCEDA_PRO_EXE){$exe=$env:LCEDA_PRO_EXE}
$exe=(Resolve-Path -LiteralPath $exe).Path
$sign=Get-AuthenticodeSignature -LiteralPath $exe
if($sign.Status -ne 'Valid' -or $sign.SignerCertificate.Subject -notmatch '91440300795432869Y'){throw 'Wrong publisher'}
if((Get-FileHash -LiteralPath $exe).Hash -ne '2093e35d77eab5b10e05f507fc5822de8893c30f8457a22c81793afbf068a3e5'){throw 'Wrong Pro binary. Check bootstrap.ps1.'}
$found=Get-Process -Name lceda-pro -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $exe}
if(-not $found){
    # This is the interactive editor window requested by the user. All work sessions remain hidden until show.
    Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -WindowStyle Normal
}
$env:PYTHONUTF8='1'
for($attempt=1;$attempt -le 5;$attempt++){
    & $py -X utf8 -B (Join-Path $PSScriptRoot 'agent.py') editor_status
    if($LASTEXITCODE -eq 0){return}
    if($attempt -lt 5){Start-Sleep -Seconds 3}
}
throw 'Editor is not connected in local mode. Check Pro version, session type and any prompts without closing user projects.'
