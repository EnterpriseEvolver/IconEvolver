$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$folder = $PSScriptRoot
$scenes = Get-Content -Raw (Join-Path $folder 'scenes.json') | ConvertFrom-Json
$ffmpeg = 'D:\git\IconPress\build\m7-media\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe'
$list = @()
for ($i=0; $i -lt $scenes.Count; $i++) {
    $n = '{0:00}' -f ($i+1)
    $wav = Join-Path $folder "scene-$n.wav"
    $voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $voice.Rate = 0
    $voice.SetOutputToWaveFile($wav)
    $voice.Speak($scenes[$i].narration)
    $voice.Dispose()
    $segment = Join-Path $folder "segment-$n.mp4"
    & $ffmpeg -hide_banner -loglevel error -y -loop 1 -i (Join-Path $folder "scene-$n.png") -i $wav -c:v libx264 -preset fast -tune stillimage -crf 25 -c:a aac -b:a 128k -pix_fmt yuv420p -r 25 -shortest $segment
    if ($LASTEXITCODE -ne 0) { throw "Encoding scene $n failed" }
    $list += "file 'segment-$n.mp4'"
}
$list | Set-Content -Encoding ascii (Join-Path $folder 'concat.txt')
& $ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i (Join-Path $folder 'concat.txt') -c copy -movflags +faststart (Join-Path $folder 'IconEvolver-Week2-Demo.mp4')
if ($LASTEXITCODE -ne 0) { throw 'Concatenation failed' }
