param([string]$BaseName = 'A2_technical')
$ErrorActionPreference = 'Stop'
$project = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$directory = Join-Path $project 'outputs/a2_cross_eval_flash_v2'
$inputFile = Join-Path $directory "$BaseName.pptx"
$prev = Join-Path $directory 'local'
$findings = @()
$powerpoint = New-Object -ComObject PowerPoint.Application
$presentation = $null
try {
    $presentation = $powerpoint.Presentations.Open($inputFile, $true, $false, $false)
    $count = $presentation.Slides.Count
    foreach ($page in $presentation.Slides) {
        $i = $page.SlideIndex
        foreach ($obj in $page.Shapes) {
            if ($obj.HasTextFrame -and $obj.TextFrame.HasText) {
                $tr = $obj.TextFrame.TextRange
                $bw = [double]$tr.BoundWidth
                $bh = [double]$tr.BoundHeight
                if ($bw -gt $obj.Width + 1.2 -or $bh -gt $obj.Height + 3.5) {
                    $findings += [pscustomobject]@{slide=$i; name=$obj.Name; text=$tr.Text; w=$obj.Width; real_w=$bw; h=$obj.Height; real_h=$bh}
                }
            }
        }
        $page.Export((Join-Path $prev "$BaseName-$i-preview.png"),'PNG',1440,930)
        $page.Export((Join-Path $directory "$BaseName-$i.png"),'PNG',3000,1938)
    }
    $presentation.SaveCopyAs((Join-Path $directory "$BaseName.pdf"),32)
    $findings | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $prev "$BaseName-layout.json") -Encoding UTF8
    Write-Output "Rendered $count slides. Text fit warnings $($findings.Count)"
    $findings | Format-Table -AutoSize
} finally {
    if ($null -ne $presentation) { $presentation.Close() }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($powerpoint)
}
