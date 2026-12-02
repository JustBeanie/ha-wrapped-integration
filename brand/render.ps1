param([string]$Svg,[string]$Png,[int]$W,[int]$H)
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$uri = ([System.Uri](Resolve-Path $Svg).Path).AbsoluteUri
if (-not [System.IO.Path]::IsPathRooted($Png)) { $Png = Join-Path (Get-Location) $Png }
$p = Start-Process -FilePath $edge -ArgumentList @('--headless=new','--disable-gpu','--hide-scrollbars','--default-background-color=00000000','--force-device-scale-factor=1',"--window-size=$W,$H","--screenshot=$Png",$uri) -Wait -PassThru -WindowStyle Hidden
