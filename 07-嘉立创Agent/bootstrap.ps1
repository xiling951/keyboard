#Requires -Version 5.1
[CmdletBinding()]
param([switch]$GetEditor,[switch]$Register,[switch]$CheckOnly)
$ErrorActionPreference='Stop'
$base=Split-Path -Parent $PSScriptRoot
$sg=Join-Path $base '_work\sgl'
$local=Join-Path $env:LOCALAPPDATA 'SG12L-build'
$tool=Join-Path $sg 'toolpy'
$python=Join-Path $tool 'Scripts\python.exe'
$zig=Join-Path $local 'uv\native'
$fmt=Join-Path $sg 'docs\easyeda-format-skill'
$fmtzh=Join-Path $fmt 'skill_zh-cn'
$archive=Join-Path $PSScriptRoot 'vendor\easyeda-format-skill-zh-1.5.0.zip'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
function Confirm-SgDigest([string]$File,[string]$Expected){
    if (-not (Test-Path -LiteralPath $File -PathType Leaf)) {throw "Required file missing $File"}
    $real=(Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash
    if($real -ne $Expected){throw "SHA-256 mismatch. Existing files will not be changed. $File"}
}
function Get-SgRelease([string]$Source,[string]$Target,[string]$Digest){
    if(-not(Test-Path -LiteralPath $Target)){
        Invoke-WebRequest -UseBasicParsing -Uri $Source -OutFile $Target
    }
    Confirm-SgDigest $Target $Digest
}
function Confirm-SgPublisher([string]$Target){
    $sig=Get-AuthenticodeSignature -LiteralPath $Target
    if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '91440300795432869Y'){throw 'Expected a valid JLCEDA publisher signature'}
}
function Confirm-SgChildExit([string]$What){
    if ($LASTEXITCODE -ne 0){throw "$What failed ($LASTEXITCODE)"}
}
Confirm-SgDigest $archive '96bec731a6155dcaf5fbfab5552441a691941dc432b14560cf677afdad44b390'
$node=Get-Command node.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1
if(-not $CheckOnly){
    $null=New-Item -ItemType Directory -Force -Path $sg,$local,(Join-Path $sg 'docs'),(Join-Path $sg 'download')
    $uv=Get-Command uv.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1
    if(-not(Test-Path -LiteralPath $python)){
        & $uv.Source venv --python 3.11.9 $tool
        Confirm-SgChildExit 'Python'
    }
    & $uv.Source pip install --python $python -r (Join-Path $PSScriptRoot 'requirements.lock')
    Confirm-SgChildExit 'Project dependencies'
    if(-not(Test-Path -LiteralPath (Join-Path $zig 'Scripts\python.exe'))){
        & $uv.Source venv --python 3.11.9 $zig
        Confirm-SgChildExit 'Compiler venv'
    }
    & $uv.Source pip install --python (Join-Path $zig 'Scripts\python.exe') ziglang==0.13.0
    Confirm-SgChildExit 'Zig'
    if(-not(Test-Path -LiteralPath $fmt)){
        Expand-Archive -LiteralPath $archive -DestinationPath $fmt
    }
    if(-not(Test-Path -LiteralPath (Join-Path $fmtzh 'node_modules\ajv\package.json'))){
        if(Test-Path -LiteralPath (Join-Path $fmtzh 'node_modules')){throw 'Preserve the existing partially installed validator, use a fresh workspace.'}
        Push-Location -LiteralPath $fmtzh
        try{
            & npm.cmd ci --ignore-scripts --no-fund --no-audit
            Confirm-SgChildExit 'Official validator dependencies'
        }finally{Pop-Location}
    }
}
$editor=Join-Path $local 'LCEDA-4.1.128\app\lceda-pro.exe'
if($env:LCEDA_PRO_EXE){$editor=$env:LCEDA_PRO_EXE}
if($GetEditor -and -not $CheckOnly -and -not(Test-Path -LiteralPath $editor)){
    if($env:LCEDA_PRO_EXE){throw 'Check the selected LCEDA_PRO_EXE first'}
    $installer=Join-Path $sg 'download\lceda-official-pro-4.1.128.exe'
    $package=Join-Path $local 'innoextract.zip'
    $inno=Join-Path $local 'inno'
    $edroot=Join-Path $local 'LCEDA-4.1.128'
    Get-SgRelease 'https://image.lceda.cn/files/lceda-pro-windows-x64-4.1.128.exe' $installer '3976389f78bcae0379d1094f87e4f745ddb66820a13d757209ce0e58be5587fc'
    Confirm-SgPublisher $installer
    Get-SgRelease 'https://github.com/dscharrer/innoextract/releases/download/1.9/innoextract-1.9-windows.zip' $package '6989342c9b026a00a72a38f23b62a8e6a22cc5de69805cf47d68ac2fec993065'
    if(-not(Test-Path -LiteralPath $inno)){Expand-Archive -LiteralPath $package -DestinationPath $inno}
    if(Test-Path -LiteralPath $edroot){throw 'Existing editor tree found. Preserve it and select a verified executable.'}
    & (Join-Path $inno 'innoextract.exe') --silent --extract --output-dir $edroot $installer
    Confirm-SgChildExit 'Extraction'
}
if(-not(Test-Path -LiteralPath (Join-Path $fmtzh 'validate-source.js'))){throw 'Official source validator not installed'}
& $node.Source --version
Confirm-SgChildExit 'Node'
Push-Location -LiteralPath $fmtzh
try{
    & $node.Source -e "console.log(require('ajv/package.json').version,require('ajv-formats/package.json').version);"
    Confirm-SgChildExit 'Ajv'
}finally{Pop-Location}
& $python -X utf8 -B -c 'import sys, mcp, shapely, trimesh, pymupdf, gerbonara, scipy, numpy, yaml; print(sys.version); assert sys.version_info[:2]==(3,11)'
Confirm-SgChildExit 'Python packages'
& (Join-Path $zig 'Lib\site-packages\ziglang\zig.exe') version
Confirm-SgChildExit 'Compiler'
if(Test-Path -LiteralPath $editor){
    Confirm-SgDigest $editor '2093e35d77eab5b10e05f507fc5822de8893c30f8457a22c81793afbf068a3e5'
    Confirm-SgPublisher $editor
    Write-Output "Verified Pro $editor"
}else{Write-Warning 'Only offline Python operations available. Use -GetEditor to prepare the pinned desktop build.'}
if($Register -and -not $CheckOnly){
    & $python -X utf8 -B (Join-Path $PSScriptRoot 'register.py')
    Confirm-SgChildExit 'Project-local registration'
}
& $python -X utf8 -B (Join-Path $PSScriptRoot 'agent.py') tools
Confirm-SgChildExit 'MCP handshake'
