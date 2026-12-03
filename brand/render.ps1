param([string]$Svg,[string]$Png,[int]$W,[int]$H,[double]$Scale = 1)
# Render an SVG to PNG with headless Edge. W/H are CSS pixels; output is W*Scale x H*Scale.
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$uri = ([System.Uri](Resolve-Path $Svg).Path).AbsoluteUri
if (-not [System.IO.Path]::IsPathRooted($Png)) { $Png = Join-Path (Get-Location) $Png }
$args = @('--headless=new','--disable-gpu','--hide-scrollbars','--default-background-color=00000000',
  "--force-device-scale-factor=$Scale","--window-size=$W,$H","--screenshot=$Png",$uri)
Start-Process -FilePath $edge -ArgumentList $args -Wait -WindowStyle Hidden
