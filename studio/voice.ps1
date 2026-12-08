param([Parameter(Mandatory)][string]$Phrases, [Parameter(Mandatory)][string]$OutputDirectory)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Speech
$timingEnabled = $true
try {
    Add-Type -ReferencedAssemblies ([System.Speech.Synthesis.SpeechSynthesizer].Assembly.Location) -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Speech.Synthesis;

public static class StudioSpeechTiming {
    public static void Speak(SpeechSynthesizer voice, string text, string path) {
        var timings = new List<string>();
        EventHandler<SpeakProgressEventArgs> track = (sender, progress) => {
            lock (timings) {
                timings.Add(String.Format(CultureInfo.InvariantCulture, "{0},{1}", progress.CharacterPosition, progress.AudioPosition.Ticks));
            }
        };
        voice.SpeakProgress += track;
        try { voice.Speak(text); }
        finally { voice.SpeakProgress -= track; }
        lock (timings) { File.WriteAllLines(path, timings.ToArray()); }
    }
}
'@
} catch {
    $timingEnabled = $false
}
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $rate = [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen
    $channel = [System.Speech.AudioFormat.AudioChannel]::Mono
    $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, $rate, $channel)
    [string[]]$lines = ConvertFrom-Json -InputObject (Get-Content -Raw -LiteralPath $Phrases -Encoding UTF8)
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $path = Join-Path $OutputDirectory ('{0:D4}.wav' -f $i)
        $voice.SetOutputToWaveFile($path, $format)
        if ($timingEnabled) {
            [StudioSpeechTiming]::Speak($voice, [string]$lines[$i], [System.IO.Path]::ChangeExtension($path, '.timing'))
        } else {
            $voice.Speak([string]$lines[$i])
        }
        $voice.SetOutputToNull()
    }
    Write-Output $voice.Voice.Name
} finally {
    $voice.Dispose()
}
