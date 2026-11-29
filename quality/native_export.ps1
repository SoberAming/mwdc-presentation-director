param([string]$Deck, [string]$Directory, [int]$Width, [string]$Pages)
$ErrorActionPreference = 'Stop'
$office = New-Object -ComObject PowerPoint.Application
$opened = $null
try {
    $opened = $office.Presentations.Open($Deck, -1, 0, 0)
    $height = [int][Math]::Round($Width * $opened.PageSetup.SlideHeight / $opened.PageSetup.SlideWidth)
    $requested = if ($Pages) { $Pages.Split(',') | ForEach-Object { [int]$_ } } else { 1..$opened.Slides.Count }
    foreach ($page in $requested) {
        $slide = $opened.Slides.Item($page)
        $slide.Export((Join-Path $Directory ($page.ToString()+'.png')), 'PNG', $Width, $height)
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($slide)
    }
    $identity = @{ application = [string]$office.Name; version = [string]$office.Version; directory = [string]$office.Path }
    $identity | ConvertTo-Json -Compress
} finally {
    if ($null -ne $opened) { $opened.Close(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($opened) }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($office)
}
