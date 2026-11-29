param([Parameter(Mandatory=$true)][string]$Deck,[Parameter(Mandatory=$true)][string]$Out)
$ErrorActionPreference='Stop'
$source=(Resolve-Path -LiteralPath $Deck).Path
$application=New-Object -ComObject PowerPoint.Application
$doc=$null
try {
    $doc=$application.Presentations.Open($source,-1,0,0)
    $pages=[ordered]@{}
    foreach($slide in $doc.Slides){
        $rows=@()
        foreach($shape in $slide.Shapes){
            $rows+=@{id=[int]$shape.Id;name=[string]$shape.Name;z=[int]$shape.ZOrderPosition}
        }
        $pages[[string]$slide.SlideIndex]=$rows
    }
    $metadata=@{client=([string]$application.Name+' '+[string]$application.Version+' '+[string]$application.Path);sha256=(Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant();slides=$pages}
    [IO.File]::WriteAllText([IO.Path]::GetFullPath($Out),($metadata | ConvertTo-Json -Depth 7),[Text.UTF8Encoding]::new($false))
} finally {
    if($null -ne $doc){$doc.Close()}
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($application)
}
