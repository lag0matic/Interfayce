param(
    [switch]$SkipNativeBuild,
    [switch]$SkipProtocolRefresh,
    [string]$NativeBuildDirectory
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$outRoot = Join-Path $PSScriptRoot "out"
$stage = Join-Path $outRoot "stage"
$cache = Join-Path $PSScriptRoot ".cache"
$work = Join-Path $PSScriptRoot ".work"
# Regular packaging owns a separate build tree. Preserve the developer-build
# shortcut for callers explicitly supplying previously built binaries.
if (-not $NativeBuildDirectory) {
    $NativeBuildDirectory = if ($SkipNativeBuild) { Join-Path $projectRoot "native/build" }
                            else { Join-Path $cache "native-build" }
}
$nativeBuild = [IO.Path]::GetFullPath($NativeBuildDirectory)
$nativeBin = Join-Path $nativeBuild "bin"
$protocolRoot = Join-Path $cache "solarxr-protocol"
$protocolCommit = "7a5e15c28bb7a0a15b722a93077a7abf8d97a845"
$legacyProtocolRoot = Join-Path $cache "solarxr-protocol-legacy"
$legacyProtocolCommit = "00c38a6dc28070b30850a89c26b17928e56245d4"
$nodeVersion = "24.15.0"
$appVersion = (Get-Content -LiteralPath (Join-Path $projectRoot "VERSION") -Raw).Trim()
$parakeetModel = Join-Path $projectRoot "models\parakeet"
$parakeetFiles = @("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")

function Reset-GeneratedDirectory([string]$path) {
    $resolvedParent = [IO.Path]::GetFullPath((Split-Path -Parent $path))
    $safeRoot = [IO.Path]::GetFullPath($PSScriptRoot)
    if (-not $resolvedParent.StartsWith($safeRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to reset a generated directory outside packaging: $path"
    }
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path -Recurse -Force
    }
    New-Item -ItemType Directory -Path $path | Out-Null
}

Push-Location $projectRoot
try {
    foreach ($modelFile in $parakeetFiles) {
        if (-not (Test-Path -LiteralPath (Join-Path $parakeetModel $modelFile))) {
            throw "Required local Parakeet model file is missing: $modelFile"
        }
    }
    if (-not $SkipNativeBuild) {
        cmake -S native -B $nativeBuild
        if ($LASTEXITCODE -ne 0) { throw "Native configuration failed." }
        cmake --build $nativeBuild --config Release --target InterfayceOverlay InterfayceAudioEngine
        if ($LASTEXITCODE -ne 0) { throw "Native Release build failed." }
    }

    Reset-GeneratedDirectory $work
    python -m PyInstaller --noconfirm --clean `
        --distpath (Join-Path $work "dist") `
        --workpath (Join-Path $work "pyinstaller") `
        (Join-Path $PSScriptRoot "InterfayceService.spec")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

    if (-not (Test-Path -LiteralPath $protocolRoot)) {
        New-Item -ItemType Directory -Path $cache -Force | Out-Null
        git clone https://github.com/SlimeVR/SolarXR-Protocol.git $protocolRoot
    }
    if (-not $SkipProtocolRefresh) {
        git -C $protocolRoot fetch --all --tags --prune
        git -C $protocolRoot checkout --detach $protocolCommit
        npm --prefix $protocolRoot ci
        npm --prefix $protocolRoot run build
        if ($LASTEXITCODE -ne 0) { throw "Pinned SolarXR protocol build failed." }
    }
    if ((git -C $protocolRoot rev-parse HEAD).Trim() -ne $protocolCommit) {
        throw "SolarXR cache does not match the release pin; rerun without SkipProtocolRefresh."
    }

    if (-not (Test-Path -LiteralPath $legacyProtocolRoot)) {
        git clone https://github.com/SlimeVR/SolarXR-Protocol.git $legacyProtocolRoot
    }
    if (-not $SkipProtocolRefresh) {
        git -C $legacyProtocolRoot fetch --all --tags --prune
        git -C $legacyProtocolRoot checkout --detach $legacyProtocolCommit
        npm --prefix $legacyProtocolRoot ci
        if ($LASTEXITCODE -ne 0) { throw "Legacy SolarXR build failed." }
    }
    if ((git -C $legacyProtocolRoot rev-parse HEAD).Trim() -ne $legacyProtocolCommit) {
        throw "Legacy SolarXR cache does not match release pin."
    }
    $modelArchiveJson = python (Join-Path $PSScriptRoot "prepare_model_archive.py") $parakeetModel $cache
    if ($LASTEXITCODE -ne 0) { throw "Model archive preparation failed." }
    $modelArchiveInfo = $modelArchiveJson | ConvertFrom-Json
    Write-Host "Model archive cache hit: $($modelArchiveInfo.cached)"

    $nodeArchive = Join-Path $cache "node-v$nodeVersion-win-x64.zip"
    $nodeExtract = Join-Path $cache "node-v$nodeVersion-win-x64"
    if (-not (Test-Path -LiteralPath $nodeExtract)) {
        if (-not (Test-Path -LiteralPath $nodeArchive)) {
            Invoke-WebRequest "https://nodejs.org/dist/v$nodeVersion/node-v$nodeVersion-win-x64.zip" `
                -OutFile $nodeArchive
        }
        Expand-Archive -LiteralPath $nodeArchive -DestinationPath $cache -Force
    }

    Reset-GeneratedDirectory $stage
    Copy-Item -LiteralPath (Join-Path $nativeBin "InterfayceOverlay.exe") -Destination $stage
    Copy-Item -LiteralPath (Join-Path $nativeBin "InterfayceAudioEngine.exe") -Destination $stage
    Copy-Item -LiteralPath (Join-Path $nativeBin "openvr_api.dll") -Destination $stage
    Copy-Item -LiteralPath (Join-Path $nativeBin "interfayce.vrmanifest") -Destination $stage
    Copy-Item -LiteralPath (Join-Path $nativeBin "assets") -Destination $stage -Recurse
    Copy-Item (Join-Path $work "dist\InterfayceService") (Join-Path $stage "service") -Recurse
    New-Item -ItemType Directory -Path (Join-Path $stage "tools") -Force | Out-Null
    Copy-Item tools\slimevr_probe.cjs,tools\slimevr_reset.cjs,tools\slimevr_protocol.cjs,tools\slimevr_connection.cjs (Join-Path $stage "tools")
    foreach ($source in @($protocolRoot, $legacyProtocolRoot)) {
        $vendor = Join-Path $stage ("tools\vendor\" + (Split-Path $source -Leaf))
        New-Item -ItemType Directory -Path $vendor -Force | Out-Null
        Copy-Item (Join-Path $source "package.json") $vendor
        Copy-Item (Join-Path $source "protocol\typescript\dist") (Join-Path $vendor "protocol\typescript\dist") -Recurse
        Copy-Item (Join-Path $source "node_modules\flatbuffers") (Join-Path $vendor "node_modules\flatbuffers") -Recurse
        Copy-Item (Join-Path $source "LICENSE-MIT"),(Join-Path $source "LICENSE-APACHE") $vendor
    }
    New-Item -ItemType Directory -Path (Join-Path $stage "runtime") -Force | Out-Null
    Copy-Item (Join-Path $nodeExtract "node.exe"),(Join-Path $nodeExtract "LICENSE") `
        (Join-Path $stage "runtime")
    Copy-Item assets\branding\interfayce-icon-1024.png (Join-Path $stage "Interfayce.png")
    Copy-Item LICENSE (Join-Path $stage "LICENSE")
    $iscc = @(
        "$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $iscc) { throw "Inno Setup 6 is required to build the installer." }
    & $iscc "/DAppVersion=$appVersion" "/DModelUnpackedSize=$($modelArchiveInfo.unpacked_size)" (Join-Path $PSScriptRoot "Interfayce.iss")
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }

    Get-FileHash (Join-Path $outRoot "installer\Interfayce-Setup-$appVersion.exe") -Algorithm SHA256
} finally {
    Pop-Location
}
