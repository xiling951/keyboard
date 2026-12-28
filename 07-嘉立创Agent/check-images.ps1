#Requires -Version 5.1
<# Offline SG12L firmware verification. -Prepare installs the pinned esptool in the workspace.
No serial enumeration, target connection, flash write, system configuration or EDA session. #>
[CmdletBinding()]
param([switch]$Prepare)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$base = Split-Path -Path $PSScriptRoot -Parent
$source = @(Get-ChildItem -LiteralPath $base -Directory -Filter '06-*' | ForEach-Object {
    Get-ChildItem -LiteralPath $_.FullName -Directory | Where-Object {
        Test-Path -LiteralPath (Join-Path $_.FullName 'tests\check_firmware.py') -PathType Leaf
    }
})
if ($source.Count -ne 1) { throw 'One SG12L firmware directory is required.' }
$firmware = $source[0].FullName
$project = $source[0].Parent.FullName
$envDir = Join-Path $base '_work\sgl\flashpy'
$python = Join-Path $envDir 'Scripts\python.exe'
if ($Prepare) {
    $uvPath = (Get-Command uv.exe -CommandType Application -ErrorAction Stop).Source
    if (-not (Test-Path -LiteralPath $envDir)) {
        & $uvPath venv --python '3.11' $envDir
        if ($LASTEXITCODE) { throw 'Could not create local Python environment' }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $envDir 'pyvenv.cfg') -PathType Leaf) -or
        -not (Test-Path -LiteralPath $python -PathType Leaf)) {throw 'Missing project venv. No files replaced.'}
    & $uvPath pip install --python $python 'esptool==4.11.0'
    if ($LASTEXITCODE) {throw 'Could not install local esptool'}
    & $uvPath pip check --python $python
    if ($LASTEXITCODE) {throw 'esptool dependency check failed'}
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {throw 'Run check-images.ps1 -Prepare once with uv on PATH.'}
$version = @(& $python -I -B -m esptool version)
if ($LASTEXITCODE -or $version -notcontains '4.11.0') {throw 'Expected esptool 4.11.0. Use -Prepare.'}
$version
$files = @('SG12L-U1-0x08000000.bin','SG12L-U3-full-0x000000.bin','SG12L-U3-app-0x010000.bin')
$sums = Get-Content -LiteralPath (Join-Path $firmware 'SHA256SUMS.txt') -Encoding UTF8
foreach ($leaf in $files) {
    $name = 'bin/' + $leaf
    $digest = (Get-FileHash -LiteralPath (Join-Path $firmware $name) -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($sums -cnotcontains ($digest+'  '+$name)) {throw "SHA-256 mismatch for $name"}
    Write-Output "SHA-256 OK $leaf $digest"
}
$ios = @(Get-ChildItem -LiteralPath $project -Directory | ForEach-Object {
    $parentPath = $_.FullName
    foreach ($option in 'C','S') {
        $file = Join-Path $parentPath "$option\io.json"
        if (Test-Path -LiteralPath $file -PathType Leaf) {$file}
    }
})
if ($ios.Count -ne 2) { throw 'Missing board I/O maps.' }
& $python -I -B -X utf8 (Join-Path $firmware 'tests\check_firmware.py') --io @ios
if ($LASTEXITCODE) {throw 'Firmware or PCB pin mismatch'}
foreach ($leaf in $files[1..2]) {
    $outLines = @(& $python -I -B -m esptool --chip esp32c3 image_info (Join-Path $firmware "bin\$leaf"))
    if ($LASTEXITCODE -or @($outLines -match '^(Checksum:|Validation Hash:) .+ \(valid\)$').Count -ne 2) {
        throw "esptool validation failed for $leaf"
    }
    Write-Output "$leaf first image OK"
    $outLines | Select-Object -Last 2
}
Write-Output 'PASS - Offline images only. No hardware accessed.'
