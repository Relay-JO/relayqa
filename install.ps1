# install.ps1: install RelayQA on Windows with one line, in PowerShell, with no clone:
#
#   irm https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.ps1 | iex
#
# It writes the tool's folder (the files of `deploy/` and a `.env` with new passwords), starts the tool, opens the browser
# and prints the setup code the first run asks for, in plain lines; Docker's own lines show only when a step fails. It
# runs in the user's own window, so a refusal or a failure prints one red line, sets $LASTEXITCODE to 1 and returns,
# and never calls `exit`, which would close it. Settings, each optional: RELAYQA_VERSION (a tool version; the latest by
# default), RELAYQA_DIR (the folder; `relayqa` in the home folder), RELAYQA_PORT (8765), COMPOSE_PROJECT_NAME,
# RELAYQA_IMAGE, RELAYQA_ARCHIVE (a path or an https address of `relayqa-deploy.tar.gz`), RELAYQA_NO_BROWSER (set: do
# not open it).
# The whole install is one function called on the last line, so a download cut short runs nothing. install.sh is the
# same install for macOS and Linux. The text is ASCII: PowerShell 5.1 reads a file with no byte-order mark as ANSI.
function Install-RelayQA {
    # the repo's address, written once here: this script is downloaded alone. A test holds it equal to product.json's
    $sourceCode = 'https://github.com/Relay-JO/relayqa'
    $slug = $sourceCode.Substring('https://github.com/'.Length)

    # a refusal or a failure: one line, no error block, and a code a script can read; the caller returns after it
    function Stop-Install($text) {
        Write-Host $text -ForegroundColor Red
        $global:LASTEXITCODE = 1
    }

    $ErrorActionPreference = 'Continue'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    # 1. what it needs
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        return Stop-Install 'RelayQA needs Docker. Install Docker Desktop from https://docs.docker.com/desktop/setup/install/windows-install/, start it, and run the line again.'
    }
    docker info 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { return Stop-Install 'Docker is not running. Start Docker Desktop, wait until `docker info` answers, and run the line again.' }
    # 2.19 is the first Compose that takes `--progress quiet`, which this script and relayqa.ps1 use
    docker compose --progress quiet version 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { return Stop-Install 'RelayQA needs Docker Compose 2.19 or newer (`docker compose`). Update Docker Desktop and run the line again.' }
    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    if (-not (Test-Path -LiteralPath $tar)) { return Stop-Install 'RelayQA needs tar.exe, which comes with Windows 10 version 1803 and newer.' }

    # 2. the folder
    $dir = if ($env:RELAYQA_DIR) { $env:RELAYQA_DIR } else { Join-Path $HOME 'relayqa' }
    if (Test-Path -LiteralPath (Join-Path $dir '.env')) {
        return Stop-Install "RelayQA is installed in $dir already. To update it, run .\relayqa.cmd update in that folder."
    }

    # 3. the data: PostgreSQL keeps the password of its first start, so a new .env over an old volume never connects
    $project = if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { 'relayqa' }
    docker volume inspect "${project}_pgdata" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        return Stop-Install "The data of a tool named $project exists already (the Docker volume ${project}_pgdata), and a new .env cannot open it. Install under another name: set COMPOSE_PROJECT_NAME and run the line again. Remove that volume only when you mean to delete its data."
    }

    # 4. the tool version
    $version = $env:RELAYQA_VERSION
    if (-not $version) {
        try {
            $release = Invoke-RestMethod -Uri "https://api.github.com/repos/$slug/releases/latest" -Headers @{ 'User-Agent' = 'relayqa-install' }
        } catch {
            return Stop-Install "Could not read the latest tool version from GitHub ($($_.Exception.Message)). Set RELAYQA_VERSION to choose one."
        }
        $version = $release.tag_name -replace '^v', ''
    }
    if ($version -notmatch '^[0-9A-Za-z._-]+$') { return Stop-Install "The tool version '$version' is not a version." }
    $port = if ($env:RELAYQA_PORT) { $env:RELAYQA_PORT } else { '8765' }
    if ($port -notmatch '^[0-9]+$') { return Stop-Install "RELAYQA_PORT '$port' is not a port number." }
    Write-Host "installing $version in $dir"

    # 5. the folder's files
    $archive = if ($env:RELAYQA_ARCHIVE) { $env:RELAYQA_ARCHIVE } else { "$sourceCode/releases/download/v$version/relayqa-deploy.tar.gz" }
    $downloaded = $null
    if ($archive -match '^https://') {
        $downloaded = Join-Path ([IO.Path]::GetTempPath()) ('relayqa-deploy-' + [Guid]::NewGuid().ToString('N') + '.tar.gz')
        try { Invoke-WebRequest -Uri $archive -OutFile $downloaded -UseBasicParsing } catch { return Stop-Install "Could not download $archive ($($_.Exception.Message))." }
        $archive = $downloaded
    } elseif ($archive -match '^[A-Za-z][A-Za-z0-9+.-]*://') {
        return Stop-Install "The archive must come from https: $archive"
    } elseif (-not (Test-Path -LiteralPath $archive)) {
        return Stop-Install "The archive $archive does not exist."
    }
    try {
        $names = & $tar -tzf $archive
        if ($LASTEXITCODE -ne 0 -or -not ($names -match '^(\./)?compose\.yaml$')) { return Stop-Install "The archive $archive holds no compose.yaml." }
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        & $tar -xzf $archive -C $dir
        if ($LASTEXITCODE -ne 0) { return Stop-Install "Could not unpack $archive into $dir." }
    } finally {
        if ($downloaded) { Remove-Item -LiteralPath $downloaded -Force -ErrorAction SilentlyContinue }
    }

    # 6. .env: a password of 32 letters and digits from the system's random source, in a file only its owner reads
    $letters = [char[]]'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    $byte = New-Object byte[] 1
    $password = ''
    while ($password.Length -lt 32) {
        $random.GetBytes($byte)
        if ($byte[0] -lt 248) { $password += $letters[$byte[0] % 62] }   # 248 = 4 x 62: every letter is as likely
    }
    $image = if ($env:RELAYQA_IMAGE) { $env:RELAYQA_IMAGE } else { 'ghcr.io/' + $slug.ToLower() }
    $lines = @('POSTGRES_USER=relayqa', "POSTGRES_PASSWORD=$password", 'POSTGRES_DB=relayqa',
               "RELAYQA_IMAGE=$image", "RELAYQA_VERSION=$version", "RELAYQA_PORT=$port")
    if ($env:COMPOSE_PROJECT_NAME) { $lines += "COMPOSE_PROJECT_NAME=$env:COMPOSE_PROJECT_NAME" }
    $envFile = Join-Path (Resolve-Path -LiteralPath $dir).ProviderPath '.env'
    $noBom = New-Object Text.UTF8Encoding $false   # Compose reads a byte-order mark as part of the first key
    [IO.File]::WriteAllText($envFile, '', $noBom)
    icacls $envFile /inheritance:r /grant:r "$([Security.Principal.WindowsIdentity]::GetCurrent().Name):(F)" | Out-Null
    if ($LASTEXITCODE -ne 0) { return Stop-Install "Could not make $envFile readable by you alone." }
    [IO.File]::WriteAllText($envFile, (($lines -join "`n") + "`n"), $noBom)

    # 7. start
    Push-Location -LiteralPath $dir
    try {
        Write-Host 'starting RelayQA; the first start downloads its images, which can take a few minutes'
        docker compose --progress quiet up -d --wait --wait-timeout 300
        if ($LASTEXITCODE -ne 0) {
            docker compose logs --tail 30 app
            return Stop-Install "RelayQA did not start. Fix the cause shown above, then run in $dir : docker compose up -d --wait"
        }
        # 8. tell: the code is read from the file the server wrote, since a log line can scroll away
        $code = (docker compose exec -T app cat /data/setup-code.txt | Out-String).Trim()
    } finally {
        Pop-Location
    }
    $address = "http://127.0.0.1:$port"
    if (-not $code) { return Stop-Install "RelayQA runs at $address, but the setup code could not be read. Read it with, in $dir : docker compose exec app cat /data/setup-code.txt" }
    Write-Host "RelayQA $version runs at $address"
    Write-Host 'Create the admin there with the setup code:'
    Write-Host $code
    Write-Host "Back up and restore with .\relayqa.cmd backup and .\relayqa.cmd restore, in $dir"
    if (-not $env:RELAYQA_NO_BROWSER) { Start-Process $address }
}

Install-RelayQA
