param(
 [Parameter(Mandatory=$true)][string]$DeckPath,
 [Parameter(Mandatory=$true)][string]$Selection,
 [Parameter(Mandatory=$true)][string]$OutputDir,
 [ValidateRange(640,4096)][int]$Width=1600
)
# Isolate text ink (default) or the painted extent of an object on a temporary slide.
$ErrorActionPreference='Stop'
$deckFile=(Resolve-Path -LiteralPath $DeckPath).Path
$spec=Get-Content -LiteralPath $Selection -Raw -Encoding utf8 | ConvertFrom-Json
$out=[IO.Path]::GetFullPath($OutputDir)
[IO.Directory]::CreateDirectory($out) | Out-Null
function Digest([string]$file){(Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()}
$inputHash=Digest $deckFile
$app=New-Object -ComObject PowerPoint.Application
$deck=$null
$priorAlerts=$app.DisplayAlerts
$app.DisplayAlerts=1
try {
 $deck=$app.Presentations.Open($deckFile,-1,0,0)
 $w=[double]$deck.PageSetup.SlideWidth
 $h=[double]$deck.PageSetup.SlideHeight
 $height=[int][Math]::Round($Width*$h/$w)
 $rows=@()
 $unresolved=@()
 foreach($ref in $spec.objects){
  $num=[int]$ref.page
  $id=[int]$ref.id
  $mode=if($ref.measure){[string]$ref.measure}else{'text'}
  if($mode -notin 'text','art'){throw "Unknown optical measurement mode: $mode"}
  if($num -lt 1 -or $num -gt $deck.Slides.Count){$unresolved+=@{page=$num;id=$id;reason="Page outside this deck"};continue}
  $slide=$deck.Slides.Item($num)
  $shape=@($slide.Shapes | Where-Object Id -eq $id)
  if($shape.Count -ne 1 -or ($mode -eq 'text' -and -not $shape[0].HasTextFrame)){$unresolved+=@{page=$num;id=$id;reason="Missing object or unsupported text frame"};continue}
  $shape=$shape[0]
  $content=''
  $lines=@()
  if($mode -eq 'text'){
   $frame=$shape.TextFrame.TextRange
   $content=[string]$frame.Text
   try{for($i=1;$i -le $frame.Lines().Count;$i++){
    $line=$frame.Lines($i,1)
    $lines+=@{text=[string]$line.Text;left_pt=[double]$line.BoundLeft;top_pt=[double]$line.BoundTop;height_pt=[double]$line.BoundHeight}
   }}catch{$lines=@()}
  }
  $visible="page-$num.png"
  $slide.Export((Join-Path $out $visible),'PNG',$Width,$height)
  $duplicate=$slide.Duplicate().Item(1)
  try{
   $copy=@($duplicate.Shapes|Where-Object Id -eq $id)
   if($copy.Count -ne 1){throw "Duplicate shape ID changed."}
   if($mode -eq 'text'){$copy[0].TextFrame.TextRange.Text=''}else{$copy[0].Visible=0}
   $hidden=if($mode -eq 'text'){"page-$num-without-$id.png"}else{"page-$num-without-art-$id.png"}
   $duplicate.Export((Join-Path $out $hidden),'PNG',$Width,$height)
  }finally{$duplicate.Delete()}
  $rows+=@{page=$num;id=$id;measure=$mode;text=$content;native_lines=$lines;visible=$visible;erased=$hidden;visible_sha256=(Digest (Join-Path $out $visible));erased_sha256=(Digest (Join-Path $out $hidden));rect_pt=@([double]$shape.Left,[double]$shape.Top,[double]$shape.Width,[double]$shape.Height)}
 }
 $meta=@{source_sha256=$inputHash;renderer_name=[string]$app.Name;renderer_path=[string]$app.Path;renderer_version=[string]$app.Version;slide_size_pt=@($w,$h);objects=$rows;unresolved=$unresolved}
 if((Digest $deckFile) -ne $inputHash){throw 'Input changed during export.'}
 [IO.File]::WriteAllText((Join-Path $out 'optical-render.json'),($meta|ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
}finally{
 if($deck){$deck.Saved=-1;$deck.Close()}
 $app.DisplayAlerts=$priorAlerts
 [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}


