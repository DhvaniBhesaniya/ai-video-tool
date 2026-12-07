param([Parameter(Mandatory)][string]$Phrases, [Parameter(Mandatory)][string]$OutputDirectory)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $rate = [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen
    $channel = [System.Speech.AudioFormat.AudioChannel]::Mono
    $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, $rate, $channel)
    $lines = @(Get-Content -Raw -LiteralPath $Phrases -Encoding UTF8 | ConvertFrom-Json)
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $path = Join-Path $OutputDirectory ('{0:D4}.wav' -f $i)
        $voice.SetOutputToWaveFile($path, $format)
        $voice.Speak([string]$lines[$i])
        $voice.SetOutputToNull()
    }
    Write-Output $voice.Voice.Name
} finally {
    $voice.Dispose()
}
