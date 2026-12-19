$ErrorActionPreference = 'Stop'

function New-HexSecret([int]$ByteCount) {
  $bytes = New-Object byte[] $ByteCount
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  return [System.BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

function Read-Required([string]$Prompt) {
  while ($true) {
    $value = (Read-Host $Prompt).Trim()
    if ($value) { return $value }
    Write-Host 'A value is required.' -ForegroundColor Yellow
  }
}

$envPath = Join-Path $PSScriptRoot '.env'
if (Test-Path -LiteralPath $envPath) {
  throw '.env already exists. Keep it safe and edit it directly if needed.'
}

$domain = Read-Required 'Public DNS name for this facility (example: care.example.org)'
$facilityCode = (Read-Required 'Facility code (3-40 letters, numbers or hyphens)').ToUpperInvariant()
if ($facilityCode -notmatch '^[A-Z0-9-]{3,40}$') { throw 'Facility code format is invalid.' }
$facilityName = Read-Required 'Facility name'
$adminName = Read-Required 'Administrator display name'
$adminEmail = (Read-Required 'Administrator work email').ToLowerInvariant()
if ($adminEmail -notmatch '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}$') { throw 'Administrator email format is invalid.' }
if ($domain -notmatch '^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?$') { throw 'Public DNS name format is invalid.' }
if ($facilityName.Contains('"') -or $facilityName.Contains('$') -or $facilityName.Contains('\') -or $facilityName.Contains([char]10) -or $facilityName.Contains([char]13) -or $adminName.Contains('"') -or $adminName.Contains('$') -or $adminName.Contains('\') -or $adminName.Contains([char]10) -or $adminName.Contains([char]13)) { throw 'Names must not include quotes, dollar signs, backslashes or newlines.' }

$pgAdmin = New-HexSecret 32
$pgApp = New-HexSecret 32
$appSecret = New-HexSecret 48
$initialPassword = 'Afya-' + (New-HexSecret 20) + '9K'
$lines = @(
  'AFYA_PUBLIC_DOMAIN=' + $domain,
  'AFYA_TIMEZONE=Africa/Nairobi',
  'POSTGRES_PASSWORD=' + $pgAdmin,
  'AFYA_DB_APP_PASSWORD=' + $pgApp,
  'AFYA_SECRET_KEY=' + $appSecret,
  'AFYA_BOOTSTRAP_FACILITY_CODE=' + $facilityCode,
  'AFYA_BOOTSTRAP_FACILITY_NAME="' + $facilityName + '"',
  'AFYA_BOOTSTRAP_EMAIL=' + $adminEmail,
  'AFYA_BOOTSTRAP_ADMIN_NAME="' + $adminName + '"',
  'AFYA_BOOTSTRAP_PASSWORD=' + $initialPassword
)
[System.IO.File]::WriteAllLines($envPath, $lines, [System.Text.UTF8Encoding]::new($false))
Write-Host ''
Write-Host 'Created .env. Store this initial administrator password securely:' -ForegroundColor Green
Write-Host ('Facility code: ' + $facilityCode)
Write-Host ('Administrator: ' + $adminEmail)
Write-Host ('Initial password: ' + $initialPassword) -ForegroundColor Yellow
Write-Host ''
Write-Host 'Next: ensure DNS points to this host, allow inbound ports 80/443, then run docker compose up -d --build.'
