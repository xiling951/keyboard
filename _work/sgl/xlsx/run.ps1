#requires -Version 7.0
param(
  [string]$NodeHome = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt\dependencies\node',
  [switch]$InspectOnly,
  [switch]$CompareM04,
  [switch]$Publish
)
$ErrorActionPreference='Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
Set-Location -LiteralPath $root
$bookName = '整机采购与实价核算.xlsx'
$file = Join-Path $PSScriptRoot $bookName
if (-not $InspectOnly) {
  $env:ARTIFACT_TOOL_DOCS=Join-Path $NodeHome 'node_modules/@oai/artifact-tool/docs/spreadsheets'
  $scratch=Join-Path $env:TEMP 'SG12L-xlsx-20261228'
  New-Item -ItemType Directory -Path $scratch -Force | Out-Null
  $j=Join-Path $scratch 'node_modules'
  $pkg=Join-Path $NodeHome 'node_modules'
  if (-not (Test-Path -LiteralPath $j)) { New-Item -ItemType Junction -Path $j -Target $pkg | Out-Null }
  if ((Get-Item -LiteralPath $j).Target -ne $pkg) { throw 'Runtime junction target differs.' }
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'build.mjs') -Destination (Join-Path $scratch 'build.mjs') -Force
  $buildOptions=@()
  if($CompareM04){$buildOptions+='--compare-M04'}
  & (Join-Path $NodeHome 'bin/node.exe') (Join-Path $scratch 'build.mjs') @buildOptions
  if ($LASTEXITCODE) { throw 'Workbook build or in-memory verification failed.' }
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$package=[IO.Compression.ZipFile]::OpenRead($file)
function Read-QuotePart([string]$name) {
  $f=$package.GetEntry($name)
  if(-not $f){throw "Missing $name"}
  $stream=[IO.StreamReader]::new($f.Open())
  try {return [xml]($stream.ReadToEnd())}finally{$stream.Close()}
}
try {
  $book=Read-QuotePart 'xl/workbook.xml'
  $names=@($book.workbook.sheets.sheet|ForEach-Object {$_.GetAttribute('name')})
  if(($names -join '/') -ne '整机核价/逐项报价/货源与条件/型号核对/分色与选件') {throw 'Tab names or order'}
  if([int]$book.workbook.bookViews.workbookView.activeTab -ne 0){throw 'Opening tab'}
  $fonts=Read-QuotePart 'xl/styles.xml'
  $activeLinks=0;$totals=0
  $order='sheetPr dimension sheetViews sheetFormatPr cols sheetData sheetCalcPr sheetProtection protectedRanges scenarios autoFilter sortState dataConsolidate customSheetViews mergeCells phoneticPr conditionalFormatting dataValidations hyperlinks printOptions pageMargins pageSetup headerFooter rowBreaks colBreaks customProperties cellWatches ignoredErrors smartTags drawing legacyDrawing legacyDrawingHF picture oleObjects controls webPublishItems tableParts extLst'.Split(' ')
  $expectedPane=@('','D9','E9','D8','D9')
  foreach($i in 1..5) {
    $doc=Read-QuotePart "xl/worksheets/sheet$i.xml"
    $ws=$doc.worksheet
    $prev=-1
    foreach($child in $ws.ChildNodes){
      $id=[Array]::IndexOf($order,$child.LocalName)
      if($id -eq -1 -or $id -lt $prev -or ($id -eq $prev -and $child.LocalName -ne 'conditionalFormatting')){throw "XML order $i $($child.LocalName)"}
      $prev=$id
    }
    if($doc.SelectNodes("//*[local-name()='c' and @t='e']").Count){throw "Cached error $i"}
    $pane=$doc.SelectNodes("//*[local-name()='sheetView']/*[local-name()='pane']")
    if($pane.Count -gt 1 -or ([string]$ws.sheetViews.sheetView.pane.topLeftCell) -ne $expectedPane[$i-1]){throw "Pane $i"}
    if([double]($ws.cols.col|Where-Object min -eq '1').width -ne 2){throw "Gutter $i"}
    $cells=$doc.SelectNodes("//*[local-name()='c' and (*[local-name()='v'] or *[local-name()='f'] or *[local-name()='is'])]")
    foreach($c in $cells){
      $font=$fonts.styleSheet.fonts.font[[int]($fonts.styleSheet.cellXfs.xf[[int]$c.s].fontId)]
      if($font.name.val -ne 'Helvetica Neue' -or (($c.r -ne 'B2') -and $font.sz.val -ne '10') -or ($c.r -eq 'B2' -and $font.sz.val -ne '14')){throw "Font $i/$($c.r)"}
      if($c.f -match '^HYPERLINK'){
        if(($c.f -notmatch '^HYPERLINK\("https?://') -or (-not $c.v)){throw "Link $i/$($c.r)"}
        $activeLinks++
      }
      if($c.f){$totals++}
    }
    if($i -eq 1){
      $valid=@($ws.dataValidations.dataValidation|ForEach-Object {$_.sqref+'='+$_.formula1})
      if(($valid -join ';') -ne 'C5="C 双层白油,C 四层白油,C 四层绿油,S 双层白油,S 四层绿油";E5="小批,合单";G5="随采购方式,共享焊材和工具,仅借工具,全部自购";C7=0'){throw 'Choices'}
      if([double]($cells|Where-Object r -eq 'C9').v -ne 352.88){throw 'Default subtotal'}
    } else {
      $num=$i-1
      $t=Read-QuotePart "xl/tables/table$num.xml"
      if(-not $t.table.autoFilter.ref){throw "Filter $i"}
    }
    Write-Output "$i $($names[$i-1]) $($cells.Count) cells, XML OK"
  }
  Write-Output "$activeLinks links, $totals live formulas, verified styles, pane splits and selector values."
}finally{$package.Dispose()}
if($Publish){
  $out=Join-Path $root 'outputs/SG12L-20261228'
  New-Item -ItemType Directory -Path $out -Force|Out-Null
  $a=Join-Path $out $bookName
  $b=Join-Path $root ('06-拾光L蓝牙版/采购/'+$bookName)
  Copy-Item -LiteralPath $file -Destination $a -Force
  Copy-Item -LiteralPath $a -Destination $b -Force
  $hashes=Get-FileHash -LiteralPath @($file,$a,$b)
  if(@($hashes.Hash|Select-Object -Unique).Count -ne 1){throw 'Published file mismatch'}
  Write-Output "Verified copies $($hashes[0].Hash)"
}
