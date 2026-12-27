# Fabrique le zip portable d'une version (Windows x64), avec recomplauncher.json a sa racine.
# Rien du jeu n'y entre : le joueur fournit sa copie, et SSHDRecomp.exe --prepare construit le jeu chez lui.
#
#   packaging\package.ps1 -Version 0.2.0 -Recompia <RECOMPIA> -Build <dossier de build CMake du lanceur> -Llvm <LLVM> -Ninja <ninja.exe>
#~~~  -VulkanSdk <SDK Vulkan> -Vcpkg <vcpkg> -PythonZip <python-3.12.x-embed-amd64.zip> -Wheels <dossier de capstone et zstandard> -Out <dossier>
#
# A lancer dans un environnement MSVC (vcvars64), apres la construction du lanceur.
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [Parameter(Mandatory = $true)][string]$Recompia,
    [Parameter(Mandatory = $true)][string]$Build,
    [Parameter(Mandatory = $true)][string]$Llvm,
    [Parameter(Mandatory = $true)][string]$Ninja,
    [Parameter(Mandatory = $true)][string]$VulkanSdk,
    [Parameter(Mandatory = $true)][string]$Vcpkg,
    [Parameter(Mandatory = $true)][string]$PythonZip,
    [Parameter(Mandatory = $true)][string]$Wheels,
    [Parameter(Mandatory = $true)][string]$Out
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Repo = Split-Path $PSScriptRoot
$Name = "SSHDRecomp-$Version-windows-x64"
$P = "$Out\$Name"
$utf8 = New-Object Text.UTF8Encoding $false
if (Test-Path $P) { throw "$P existe deja : choisis un autre dossier ou supprime-le" }
New-Item -ItemType Directory -Force $P, "$P\setup", "$P\runtime", "$P\sdk\lib", "$P\sdk\obj", "$P\llvm\bin", "$P\ninja", "$P\shadertool", "$P\licenses" | Out-Null

function Copie($de, $vers, $sans = @()) {
    robocopy $de $vers /E /XD __pycache__ @sans /XF *.pyc /NFL /NDL /NJH /NJS | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "copie de $de" }
}
function Lance($exe) {
    & $exe @args
    if ($LASTEXITCODE -ne 0) { throw "$exe : code $LASTEXITCODE" }
}

# Python embarque, capstone (traducteur) et zstandard (.nup compresses)
[IO.Compression.ZipFile]::ExtractToDirectory($PythonZip, "$P\python")
foreach ($w in Get-ChildItem $Wheels -Filter *.whl) { [IO.Compression.ZipFile]::ExtractToDirectory($w.FullName, "$P\python\Lib\site-packages") }
$pth = (Get-ChildItem "$P\python" -Filter 'python*._pth').FullName
[IO.File]::WriteAllText($pth, "$([IO.Path]::GetFileNameWithoutExtension($pth)).zip`r`n.`r`nLib\site-packages`r`n..\recomp`r`nimport site`r`n", $utf8)

# traducteur nxrecomp et sa configuration du jeu
Copie "$Recompia\recomp" "$P\recomp" @('tests', 'test', 'docs')
Copy-Item "$Repo\recomp-config\*" "$P\recomp\games\sshd\" -Force

# LLVM et ninja
Copy-Item "$Llvm\bin\clang-cl.exe", "$Llvm\bin\lld-link.exe" "$P\llvm\bin\"
Copie "$Llvm\lib\clang\23\include" "$P\llvm\lib\clang\23\include"
Copie "$Llvm\lib\clang\23\lib\windows" "$P\llvm\lib\clang\23\lib\windows"
Copy-Item $Ninja "$P\ninja\ninja.exe"

# moteur et lanceur du jeu, precompiles (sans code du jeu)
$V = "$Vcpkg\installed\x64-windows-static"
Copy-Item "$Build\nxrt\nxrt_gfx.lib", "$Build\nxrt\nxrt.lib", "$Build\nxrt\third_party\pokopia-coop\pokopia_coop.lib",
    "$Build\nxrt\third_party\modtopia\nxrt_modtopia.lib", "$Build\nxrt\nxrt_imgui.lib", "$Build\nxrt\nxrt_volk.lib",
    "$Build\nxrt\nxrt_tiling.lib", "$Build\nxrt\nxrt_zstd.lib", "$Build\_deps\sdl3-build\SDL3-static.lib",
    "$V\lib\vpx.lib", "$V\lib\vorbis.lib", "$V\lib\ogg.lib",
    "$Recompia\tools\textures\build\release\astc2bc7.lib", "$Recompia\tools\textures\build\release\bc7e_ispc.lib" "$P\sdk\lib\"
Copy-Item "$Build\CMakeFiles\sshd.dir\src\sshd_main.cpp.obj", "$Build\CMakeFiles\sshd.dir\src\sshd_controls.cpp.obj" "$P\sdk\obj\"
Push-Location "$Repo\launcher\src"
Lance "$Llvm\bin\llvm-rc.exe" /nologo /fo "$P\sdk\obj\sshd.res" sshd.rc
Pop-Location
Copy-Item "$Build\astcdec-*.dll", "$Repo\runtime-files\pipeline_keys.bin", "$Repo\runtime-files\shader_order.txt" "$P\runtime\"

# traducteur de shaders autonome et spirv-val
Lance dotnet publish "$Recompia\tools\shaders\harness\SpirvHarness.csproj" -c Release -r win-x64 --self-contained true -p:SatelliteResourceLanguages=en -p:DebugType=none -o "$P\shadertool" -v q
Copy-Item "$VulkanSdk\Bin\spirv-val.exe" "$P\shadertool\"

# programme du joueur, preparation, profil RecompLauncher
Lance "$Llvm\bin\clang-cl.exe" /nologo /O2 /MT /W4 /EHsc /std:c++20 /utf-8 "$Repo\setup\SSHDRecomp.cpp" "/Fo$Out\SSHDRecomp.obj" "/Fe$P\SSHDRecomp.exe" /link /subsystem:windows user32.lib shell32.lib ole32.lib
Copy-Item "$Repo\setup\prepare.py", "$Repo\setup\fetch_msvc.py" "$P\setup\"
Copy-Item "$Repo\recomplauncher.json" "$P\"

# licences
Copy-Item "$Repo\LICENSE" "$P\LICENSE.txt"
Copy-Item "$Recompia\tools\shaders\licenses\*" "$P\licenses\"
if (Test-Path "$Llvm\LICENSE.TXT") { Copy-Item "$Llvm\LICENSE.TXT" "$P\licenses\LICENSE.llvm.txt" }
foreach ($d in @(Get-ChildItem "$V\share", "$Recompia\runtime\third_party" -Directory) + @(Get-ChildItem "$Build\_deps" -Directory -Filter '*-src')) {
    $f = Get-ChildItem $d.FullName -File | Where-Object { $_.Name -match '^(licen[sc]e|copying|copyright)' } | Select-Object -First 1
    if ($f) { Copy-Item $f.FullName "$P\licenses\LICENSE.$($d.Name -replace '-src$', '').txt" }
}

# versions : la preparation ne reconstruit que ce qui a change
function Empreinte($dossiers) {
    $t = foreach ($d in $dossiers) { Get-ChildItem "$P\$d" -Recurse -File | Sort-Object FullName | ForEach-Object { $_.FullName.Substring($P.Length) + (Get-FileHash $_.FullName).Hash } }
    $h = [Security.Cryptography.SHA256]::Create().ComputeHash($utf8.GetBytes($t -join "`n"))
    return ([BitConverter]::ToString($h) -replace '-', '').Substring(0, 16).ToLower()
}
$j = [ordered]@{ version = $Version; game = (Empreinte 'recomp', 'sdk'); shaders = (Empreinte 'shadertool'); msvc = $env:VCToolsVersion }
[IO.File]::WriteAllText("$P\setup\versions.json", (($j | ConvertTo-Json) -replace "`r", '') + "`n", $utf8)

$zip = "$Out\$Name.zip"
if (Test-Path $zip) { Remove-Item $zip }
[IO.Compression.ZipFile]::CreateFromDirectory($P, $zip, 'Optimal', $false)
'{0} : {1:N0} Mo' -f $zip, ((Get-Item $zip).Length / 1MB)
