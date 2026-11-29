# relayqa.ps1: the admin's commands for the tool in this folder (Windows), run through relayqa.cmd:
#
#   .\relayqa.cmd backup
#   .\relayqa.cmd restore backups\<file> [--yes]
#   .\relayqa.cmd update [VERSION]
#
# The logic of a backup is backup.sh, run in the `backup` service. This script does what a container cannot: it asks the
# server which revisions it knows, asks before it replaces anything, and stops and starts `app`. `update` starts only on
# a healthy tool: it pulls the new image (a version with no image stops it before anything changes), stops `app`, backs
# up, moves the new tool version's files over this folder's, names the version in `.env` and starts it; the latest
# version by default. A failure after the files began to move goes back by itself: the previous files and version, and a
# restore of that backup. RELAYQA_ARCHIVE (a path or an https address of `relayqa-deploy.tar.gz`) takes the files from
# there instead. Each command prints what it does in plain lines; Docker's own lines show only when a step fails.
# Exit codes: 0 done, 2 refused (no file, not "yes", a backup that does not fit or cannot be restored whole, an archive
# with no compose.yaml, a tool that is not healthy; nothing was changed),
# 1 a step failed. The text is ASCII: PowerShell 5.1 reads a file with no byte-order mark as ANSI.
Set-Location -LiteralPath $PSScriptRoot

# the repo's address, written once here: this script runs alone in the tool's folder. A test holds it equal to product.json's
$sourceCode = 'https://github.com/Relay-JO/relayqa'
# the docs site's page that tells what to do when going back fails, on GitHub Pages: <owner, lower case>.github.io/<repo>
$owner, $repo = $sourceCode.Substring('https://github.com/'.Length) -split '/'
$updatePage = "https://$($owner.ToLower()).github.io/$repo/guide/run-the-tool#after-an-update"

function Refuse($text) {
    [Console]::Error.WriteLine($text)
    exit 2
}

# `docker compose` with no line of its progress: what a container says shows, and Docker's own error when a command fails.
function Invoke-Compose { docker compose --progress quiet @args }

# One step of backup.sh, in the `backup` service; a step that does not end well ends this script with its exit code.
function Step {
    Invoke-Compose run --rm -T backup @args
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# Give `check` the revisions the code of the version `.env` names knows: it refuses a backup that holds a newer one.
# $LASTEXITCODE says whether the server answered.
function Read-Schema {
    $schema = Invoke-Compose run --rm -T app python -m app.cli schema
    if ($LASTEXITCODE -eq 0) { $env:RELAYQA_SCHEMA = $schema | Select-Object -Last 1 }
}

# Replace the tool's data with a backup that passed `check`: stop `app`, restore, start it, and compare the counts. Its
# lines flow to the caller; $script:restored says how it ended: 0 done, 2 refused with the tool's data as it was, 1 a
# step failed.
function Restore-Backup($name) {
    $script:restored = 1
    Invoke-Compose stop app
    if ($LASTEXITCODE -ne 0) { return }
    Invoke-Compose run --rm -T backup restore $name
    if ($LASTEXITCODE -ne 0) {
        if ($LASTEXITCODE -eq 2) { $script:restored = 2 }
        return
    }
    Invoke-Compose up -d --wait --wait-timeout 300
    if ($LASTEXITCODE -ne 0) { return }
    Invoke-Compose run --rm -T backup verify $name
    if ($LASTEXITCODE -eq 0) { $script:restored = 0 }
}

# Write `.env` with its one line naming a tool version: the new text goes into the old file, which keeps its access
# rights, with no byte-order mark.
function Write-EnvVersion($file, $text, $version) {
    $changed = [regex]::Replace($text, '(?m)^RELAYQA_VERSION=[^\r\n]*', "RELAYQA_VERSION=$version")
    [IO.File]::WriteAllText($file, $changed, (New-Object Text.UTF8Encoding $false))
}

# Go back from an update that failed: put the previous files back (remove what the update added), name the previous
# version in `.env`, and restore the backup the update wrote, which stops `app` first. No question: the backup is seconds
# old and the update's own. The files come first: Compose runs no command on a `compose.yaml` it refuses.
# $script:wentBack says whether the previous version runs again on the data it had.
function Undo-Update($staging, $added, $replaced, $envFile, $envText, $version, $backup) {
    $script:wentBack = $false
    foreach ($name in @($added) + @($replaced)) {
        $path = Join-Path $PSScriptRoot $name
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Stop }
        if ($name -in $replaced) { Move-Item -LiteralPath (Join-Path $staging "old\$name") -Destination $path -ErrorAction Stop }
    }
    Write-EnvVersion $envFile $envText $version
    Read-Schema
    if ($LASTEXITCODE -ne 0) { return }
    Invoke-Compose run --rm -T backup check $backup
    if ($LASTEXITCODE -ne 0) { return }
    Restore-Backup $backup
    $script:wentBack = $script:restored -eq 0
}

# `update`, as a function that returns its exit code, so its `finally` removes `.update/` and the download on every way out.
function Invoke-Update($versions) {
    if ($versions.Count -gt 1) { [Console]::Error.WriteLine('usage: .\relayqa.cmd update [VERSION]'); return 2 }
    # 1. the target
    $envFile = Join-Path $PSScriptRoot '.env'
    $envText = if (Test-Path -LiteralPath $envFile) { [IO.File]::ReadAllText($envFile) } else { '' }
    $found = [regex]::Match($envText, '(?m)^RELAYQA_VERSION=([^\r\n]*)')
    $current = $found.Groups[1].Value.Trim()
    if (-not $found.Success -or -not $current) {
        [Console]::Error.WriteLine("no RELAYQA_VERSION in .env: run this in the tool's folder")
        return 2
    }
    # an `app` container must be healthy: between two restarts it reads running and not unhealthy, so anything else is
    # refused. What runs wins over `.env`: the way back is to the version that runs. No container: it was stopped by hand.
    $state = (docker compose ps app --format '{{.Image}}|{{.State}}|{{.Health}}' 2>$null | Select-Object -First 1)
    if ($state) {
        $parts = "$state" -split '\|'
        if ($parts[1] -ne 'running' -or $parts[2] -ne 'healthy') {
            [Console]::Error.WriteLine('RelayQA is not healthy, so nothing was updated: wait until it runs, or read: docker compose logs app')
            return 2
        }
        if ($parts[0] -match ':([^:/]+)$') { $current = $Matches[1] }
    }
    $target = if ($versions.Count -eq 1) { $versions[0] } else { '' }
    if (-not $target) {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        try {
            $release = Invoke-RestMethod -Uri ('https://api.github.com/repos/' + $sourceCode.Substring('https://github.com/'.Length) + '/releases/latest') -Headers @{ 'User-Agent' = 'relayqa-update' }
        } catch {
            [Console]::Error.WriteLine("Could not read the latest tool version from GitHub ($($_.Exception.Message)). Name one: .\relayqa.cmd update VERSION")
            return 1
        }
        $target = $release.tag_name -replace '^v', ''
    }
    if ($target -notmatch '^[0-9A-Za-z._-]+$') { [Console]::Error.WriteLine("The tool version '$target' is not a version."); return 2 }
    if ($target -eq $current) { Write-Host "$target runs already"; return 0 }

    $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
    $archive = if ($env:RELAYQA_ARCHIVE) { $env:RELAYQA_ARCHIVE } else { "$sourceCode/releases/download/v$target/relayqa-deploy.tar.gz" }
    $downloaded = $null
    # .update/new holds the new version's files; .update/old, the folder's files they replace, until the new version runs
    $staging = Join-Path $PSScriptRoot '.update'
    $keepStaging = $false
    try {
        # 2. the files: unpacked inside this folder, so the swap is a rename
        if ($archive -match '^https://') {
            $downloaded = Join-Path ([IO.Path]::GetTempPath()) ('relayqa-deploy-' + [Guid]::NewGuid().ToString('N') + '.tar.gz')
            $ProgressPreference = 'SilentlyContinue'
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            try { Invoke-WebRequest -Uri $archive -OutFile $downloaded -UseBasicParsing } catch {
                [Console]::Error.WriteLine("Could not download $archive ($($_.Exception.Message)).")
                return 1
            }
            $archive = $downloaded
        } elseif ($archive -match '^[A-Za-z][A-Za-z0-9+.-]*://') {
            [Console]::Error.WriteLine("The archive must come from https: $archive"); return 2
        } elseif (-not (Test-Path -LiteralPath $archive)) {
            [Console]::Error.WriteLine("The archive $archive does not exist."); return 2
        }
        $names = & $tar -tzf $archive
        if ($LASTEXITCODE -ne 0 -or -not ($names -match '^(\./)?compose\.yaml$')) {
            [Console]::Error.WriteLine("The archive $archive holds no compose.yaml."); return 2
        }
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
        $new = Join-Path $staging 'new'
        New-Item -ItemType Directory -Path $new, (Join-Path $staging 'old') | Out-Null
        & $tar -xzf $archive -C $new
        if ($LASTEXITCODE -ne 0) { [Console]::Error.WriteLine("Could not unpack $archive."); return 1 }

        # the image, before anything changes: a tool version with no image stops here
        $env:RELAYQA_VERSION = $target
        try { $newImage = docker compose config --images 2>$null | Where-Object { $_ -like "*:$target" } | Select-Object -Last 1 }
        finally { Remove-Item Env:RELAYQA_VERSION -ErrorAction SilentlyContinue }
        if (-not $newImage) { [Console]::Error.WriteLine('Could not read the image name from compose.yaml and .env. Nothing was changed.'); return 1 }
        Write-Host "updating RelayQA from $current to $target"
        docker image inspect $newImage 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            $said = @(docker pull $newImage 2>&1 | ForEach-Object { "$_" })
            if ($LASTEXITCODE -ne 0) {
                $said | Out-Host
                [Console]::Error.WriteLine("Could not pull $newImage. Nothing was changed.")
                return 1
            }
        }
        # 3. `app` stops before the backup: a write taken after the backup would be in neither it nor the data after a way back
        Write-Host 'RelayQA stops while it updates; first, a backup of what it holds:'
        Invoke-Compose stop app | Out-Host
        if ($LASTEXITCODE -ne 0) { [Console]::Error.WriteLine('Could not stop RelayQA. Nothing was updated.'); return 1 }
        # the backup, by the same step `backup` runs; its file name is what the way back restores
        New-Item -ItemType Directory -Force -Path backups | Out-Null
        $created = @(Invoke-Compose run --rm -T backup create)
        $ended = $LASTEXITCODE
        $created | Out-Host
        $named = $created | Select-String -Pattern '^backup: backups/(relayqa-backup-\S+\.tar) ' | Select-Object -Last 1
        if ($ended -ne 0 -or -not $named) {
            # nothing changed yet: the container that ran starts again as it was
            if ($state) {
                Invoke-Compose start app | Out-Host
                if ($LASTEXITCODE -ne 0) {
                    [Console]::Error.WriteLine('The backup failed. Nothing was updated, and RelayQA did not start again: docker compose up -d')
                    return 1
                }
            }
            [Console]::Error.WriteLine('The backup failed. Nothing was updated.')
            if ($ended -ne 0) { return $ended }
            return 1
        }
        $backup = $named.Matches[0].Groups[1].Value

        # From here a failure goes back by itself.
        # 4. the swap: the files only, never .env or backups/; each file replaced waits in .update/old
        $added = @()
        $replaced = @()
        try {
            foreach ($item in Get-ChildItem -LiteralPath $new -Force | Where-Object { $_.Name -notin @('backups', '.env') }) {
                $destination = Join-Path $PSScriptRoot $item.Name
                if (Test-Path -LiteralPath $destination) {
                    Move-Item -LiteralPath $destination -Destination (Join-Path $staging "old\$($item.Name)") -ErrorAction Stop
                    $replaced += $item.Name
                } else {
                    $added += $item.Name
                }
                Move-Item -LiteralPath $item.FullName -Destination $destination -ErrorAction Stop
            }
            # 5. .env: one line changes
            Write-EnvVersion $envFile $envText $target
            # 6. start
            Write-Host "starting $target"
            Invoke-Compose up -d --wait --wait-timeout 300 | Out-Host
            $started = $LASTEXITCODE -eq 0
        } catch {
            [Console]::Error.WriteLine($_.Exception.Message)
            $started = $false
        }
        if (-not $started) {
            # the app's log first, since it says why; then the way back, whose own lines show only when it fails
            docker compose logs --tail 30 app | Out-Host
            $script:wentBack = $false
            $said = @()
            try {
                Undo-Update $staging $added $replaced $envFile $envText $current $backup 2>&1 | ForEach-Object { $said += "$_" }
            } catch { $said += $_.Exception.Message }
            if ($script:wentBack) {
                [Console]::Error.WriteLine("$target did not start; RelayQA runs $current again, with your data as it was")
            } else {
                $said | Out-Host
                # previous files that did not return stay in .update/old for the admin
                $keepStaging = [bool](Get-ChildItem -LiteralPath (Join-Path $staging 'old') -Force)
                [Console]::Error.WriteLine("$target did not start, and going back to $current failed: follow $updatePage with backups\$backup")
            }
            return 1
        }
        # 7. tell: the version is what the server says it is
        $address = (docker compose port app 8765 | Out-String).Trim()
        try { $running = (Invoke-RestMethod -Uri "http://$address/api/health").version } catch { $running = $null }
        if (-not $running) {
            [Console]::Error.WriteLine("RelayQA started on $target, but its version could not be read from http://$address/api/health")
            return 1
        }
        Write-Host "updated from $current; the server runs $running"
        Write-Host 'Hard-refresh the browser (Ctrl+F5) so it drops the old pages.'
        return 0
    } finally {
        if (-not $keepStaging -and (Test-Path -LiteralPath $staging)) { Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue }
        if ($downloaded) { Remove-Item -LiteralPath $downloaded -Force -ErrorAction SilentlyContinue }
    }
}

$command = $args | Select-Object -First 1
$rest = @($args | Select-Object -Skip 1)

if ($command -eq 'backup') {
    New-Item -ItemType Directory -Force -Path backups | Out-Null
    Write-Host 'backing up every project and attachment:'
    Step create
    Write-Host 'Copy the file to a place outside this machine.'
    exit 0
}
if ($command -eq 'update') {
    exit (Invoke-Update $rest)
}
if ($command -ne 'restore') {
    Refuse 'usage: .\relayqa.cmd backup | restore backups\<file> [--yes] | update [VERSION]'
}

$yes = $rest -contains '--yes'
$file = ($rest | Where-Object { $_ -ne '--yes' } | Select-Object -Last 1)
# the file is read inside the `backup` service, which sees `backups/` alone
$file = "$file".Replace('\', '/') -replace '^\./', ''
if ($file -notmatch '^backups/[^/]+$') { Refuse 'put the file in backups/ first' }
$name = $file.Substring('backups/'.Length)
if (-not (Test-Path -LiteralPath "backups/$name" -PathType Leaf)) { Refuse 'put the file in backups/ first' }

Read-Schema
if ($LASTEXITCODE -ne 0) { exit 1 }
Step check $name
if (-not $yes) {
    $answer = Read-Host 'This replaces every project and every attachment in this tool. Type yes to go on'
    if ($answer -ne 'yes') { Refuse 'nothing was changed' }
}
Write-Host 'before anything is replaced, a backup of what the tool holds now:'
Step create
Write-Host 'restoring; RelayQA stops until it ends'
Restore-Backup $name
# refused before the swap: the tool's data is as it was, so the tool starts on it again
if ($restored -eq 2) {
    Invoke-Compose up -d --wait --wait-timeout 300
    if ($LASTEXITCODE -ne 0) { [Console]::Error.WriteLine('nothing was changed, but app did not start again: docker compose up -d'); exit 1 }
    Refuse 'the tool runs again on the data it had'
}
if ($restored -ne 0) { [Console]::Error.WriteLine('a step failed: restore the backup above to return to what the tool held'); exit 1 }
Write-Host 'RelayQA runs on the restored data. Hard-refresh the browser (Ctrl+F5).'
exit 0
