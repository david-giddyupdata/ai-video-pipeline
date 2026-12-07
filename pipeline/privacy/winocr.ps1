# OCR every image in a folder with Windows' built-in engine (Windows.Media.Ocr); one JSON line per image on stdout.
# Used by pipeline.privacy for the advisory privacy scan (SPEC 10). Usage: powershell -File winocr.ps1 <folder>
param([string]$Folder)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$type) {
    $t = $asTaskGeneric.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result
}
[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime] | Out-Null
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
Get-ChildItem -Path $Folder -Include *.png, *.jpg -Recurse | Sort-Object Name | ForEach-Object {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($_.FullName)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    # The engine deskews the image when it judges the text tilted (TextAngle, degrees) and gives every word's box in
    # that rotated frame, not the image's: on the avatar stage the ceiling's diagonal lines read as a 12.8-degree tilt
    # and each box landed up to 170 px from its word (job W, 2026-11-15). Each box's centre is turned back about the
    # image's centre by TextAngle; its width and height stay (the text is level in the image).
    $ang = $result.TextAngle
    $rad = if ($ang) { [double]$ang * [Math]::PI / 180.0 } else { 0.0 }
    $cs = [Math]::Cos($rad); $sn = [Math]::Sin($rad)
    $cx = $bitmap.PixelWidth / 2.0; $cy = $bitmap.PixelHeight / 2.0
    $lines = @($result.Lines | ForEach-Object {
        $words = @(@($_.Words) | ForEach-Object {
            $r = $_.BoundingRect
            $x = $r.X; $y = $r.Y
            if ($rad -ne 0.0) {
                $dx = $r.X + $r.Width / 2.0 - $cx; $dy = $r.Y + $r.Height / 2.0 - $cy
                $x = $cx + $dx * $cs - $dy * $sn - $r.Width / 2.0
                $y = $cy + $dx * $sn + $dy * $cs - $r.Height / 2.0
            }
            @{ t = $_.Text; x = [int]$x; y = [int]$y; w = [int]$r.Width; h = [int]$r.Height } })
        @{ text = $_.Text; x = $words[0].x; y = $words[0].y; words = $words } })
    $stream.Dispose()
    (@{ file = $_.Name; angle = $ang; lines = $lines } | ConvertTo-Json -Compress -Depth 4)
}
