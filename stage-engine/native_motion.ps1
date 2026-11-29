param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Plan,
    [Parameter(Mandatory)][string]$Output,
    [string]$Python = 'python'
)
# PowerPoint writes the animation tree. Only that tree and the presenter's cues
# are transplanted back, so an Office save cannot normalize the other slides.
$ErrorActionPreference = 'Stop'
$sourceFile = (Get-Item -LiteralPath $Source).FullName
$planFile = (Get-Item -LiteralPath $Plan).FullName
$finalFile = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
if ([IO.Path]::GetExtension($sourceFile) -ine '.pptx' -or [IO.Path]::GetExtension($finalFile) -ine '.pptx') {
    throw 'Use PPTX source and output files.'
}
if (Test-Path -LiteralPath $finalFile) { throw 'Choose a new output file.' }
$prefix = Join-Path ([IO.Path]::GetDirectoryName($finalFile)) ([Guid]::NewGuid().ToString('N'))
$snapshot = "$prefix-source.pptx"
$native = "$prefix-office.pptx"
$candidate = "$prefix-candidate.pptx"
$effectIds = @{appear=1; fade=10; wipe=22; pulse=59}
$triggerIds = @{click=1; with=2; after=3}
$directionIds = @{up=1; right=2; down=3; left=4}
$defaults = @{appear=0.01; fade=0.35; wipe=0.35; pulse=0.22}
$app = $null
$deck = $null

function Read-Number($item, [string]$field, [double]$fallback) {
    if ($null -eq $item.PSObject.Properties[$field]) { return $fallback }
    $value = $item.$field
    if ($value -is [bool] -or $value -is [string] -or $null -eq $value) { throw "Invalid $field." }
    $number = [double]$value
    if ($number -lt 0 -or [double]::IsNaN($number) -or [double]::IsInfinity($number)) { throw "Invalid $field." }
    return $number
}

try {
    $planText = [IO.File]::ReadAllText($planFile)
    $config = $planText | ConvertFrom-Json
    $pages = @($config.slides)
    if (-not $pages.Count -or $null -eq $pages[0]) { throw 'Supply at least one planned slide.' }
    [IO.File]::Copy($sourceFile, $snapshot)
    if ($config.source_sha256 -and (Get-FileHash -LiteralPath $snapshot).Hash -ine $config.source_sha256) { throw 'Source fingerprint changed.' }
    $app = New-Object -ComObject PowerPoint.Application
    $deck = $app.Presentations.Open($snapshot, -1, 0, 0)
    $expected = @{}
    foreach ($page in $pages) {
        $number = [int]$page.page
        if ($page.page -isnot [ValueType] -or $page.page -is [bool] -or $number -ne [double]$page.page -or $number -lt 1 -or $number -gt $deck.Slides.Count -or $expected.ContainsKey($number)) { throw "Invalid or repeated page: $number" }
        $slide = $deck.Slides.Item($number)
        $sequence = $slide.TimeLine.MainSequence
        if ($sequence.Count -or $slide.TimeLine.InteractiveSequences.Count) { throw "Slide $number has existing animations. Reconcile in PowerPoint or start from the static source." }
        if (-not $page.beats) { throw "Missing beats on slide $number." }
        $rows = [Collections.Generic.List[object]]::new()
        $used = [Collections.Generic.HashSet[string]]::new()
        foreach ($beat in $page.beats) {
            if ([string]::IsNullOrWhiteSpace($beat.cue) -or -not $beat.effects) { throw "A beat needs spoken cue text and effects on slide $number." }
            $first = $true
            foreach ($item in $beat.effects) {
                $kind = [string]$item.effect
                $trigger = [string]$item.trigger
                $name = [string]$item.target
                if (-not $effectIds.ContainsKey($kind) -or -not $triggerIds.ContainsKey($trigger) -or (($trigger -eq 'click') -ne $first)) { throw "Invalid effect or trigger in the beat on slide $number for $name." }
                $first = $false
                $hits = @($slide.Shapes | Where-Object { $_.Name -ceq $name })
                if ([string]::IsNullOrWhiteSpace($name) -or $hits.Count -ne 1) { throw "Expected one top-level shape '$name' on slide $number." }
                if (-not $used.Add($name) -and $kind -ne 'pulse') { throw "An entrance must be the first effect for '$name' on slide $number." }
                $direction = [string]$item.direction
                if ($kind -eq 'wipe' -and -not $direction) { $direction = 'right' }
                if (($kind -eq 'wipe' -and -not $directionIds.ContainsKey($direction)) -or ($kind -ne 'wipe' -and $direction)) { throw "Invalid direction for '$name'." }
                $duration = Read-Number $item 'duration' $defaults[$kind]
                $delay = Read-Number $item 'delay' 0
                if ($duration -lt 0.001) { throw "Duration must be at least 0.001 seconds for '$name'." }
                $effect = $sequence.AddEffect($hits[0], $effectIds[$kind], 0, $triggerIds[$trigger])
                if ($kind -eq 'wipe') { $effect.EffectParameters.Direction = $directionIds[$direction] }
                if ($kind -eq 'pulse') {
                    $scale = $effect.Behaviors.Item(1).ScaleEffect
                    $scale.ByX = 106
                    $scale.ByY = 106
                    $effect.Timing.AutoReverse = -1
                }
                $effect.Timing.Duration = [single]$duration
                $effect.Timing.TriggerDelayTime = [single]$delay
                $rows.Add([pscustomobject]@{target=$name; kind=$kind; trigger=$trigger; duration=$duration; delay=$delay; direction=$direction})
            }
        }
        $expected[$number] = $rows
    }
    $deck.SaveCopyAs($native, 24)
    $deck.Close()
    $deck = $null
    # Send the parsed plan read at startup, including non-ASCII object names,
    # to the helper as a private UTF-8 file.
    $frozenPlan = "$prefix-plan.json"
    [IO.File]::WriteAllText($frozenPlan, $planText, [Text.UTF8Encoding]::new($false))
    & $Python -B (Join-Path $PSScriptRoot 'native_parts.py') $snapshot $native $frozenPlan $candidate
    if ($LASTEXITCODE -ne 0) { throw 'Could not join the animation and the original source.' }
    $deck = $app.Presentations.Open($candidate, -1, 0, 0)
    foreach ($number in $expected.Keys) {
        $actual = $deck.Slides.Item($number).TimeLine.MainSequence
        $rows = $expected[$number]
        if ($actual.Count -ne $rows.Count) { throw "Reopened slide $number has a different effect count." }
        for ($i=0; $i -lt $rows.Count; $i++) {
            $row = $rows[$i]
            $effect = $actual.Item($i+1)
            if ($effect.Shape.Name -cne $row.target -or $effect.EffectType -ne $effectIds[$row.kind] -or $effect.Timing.TriggerType -ne $triggerIds[$row.trigger] -or
                [Math]::Abs($effect.Timing.Duration - $row.duration) -gt 0.005 -or [Math]::Abs($effect.Timing.TriggerDelayTime - $row.delay) -gt 0.005) { throw "Reopened effect $($i+1) differs on slide $number." }
            if ($row.kind -eq 'wipe' -and $effect.EffectParameters.Direction -ne $directionIds[$row.direction]) { throw 'Changed wipe direction.' }
            if ($row.kind -eq 'pulse' -and ($effect.Timing.AutoReverse -ne -1 -or [Math]::Abs($effect.Behaviors.Item(1).ScaleEffect.ByX - 106) -gt .01 -or [Math]::Abs($effect.Behaviors.Item(1).ScaleEffect.ByY - 106) -gt .01)) { throw 'Changed emphasis scale or return.' }
        }
    }
    $deck.Close()
    $deck = $null
    [IO.File]::Move($candidate, $finalFile)
    "PowerPoint reopened and verified the native timeline for $($expected.Count) slide(s)."
} finally {
    if ($null -ne $deck) { $deck.Close() }
    if ($null -ne $app) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app) }
    foreach ($scratchFile in @($snapshot, $native, $candidate, "$prefix-plan.json")) {
        if ([IO.File]::Exists($scratchFile)) { [IO.File]::Delete($scratchFile) }
    }
}
