param([ValidateSet("System","Security","Application")][string]$Channel)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$filter = @{LogName=$Channel; StartTime=(Get-Date).AddHours(-24)}
if ($Channel -eq "Security") {
    $filter.Id = @(4625,4740,1102)
    $filter.ProviderName = @("Microsoft-Windows-Security-Auditing","Microsoft-Windows-Eventlog")
} else {
    $filter.Level = @(1,2)
}
try {
    $rows = @(Get-WinEvent -FilterHashtable $filter -MaxEvents 30 -ErrorAction Stop | ForEach-Object {
        [pscustomobject]@{
            id=[int]$_.Id
            at=$_.TimeCreated.ToUniversalTime().ToString("o")
            source=$_.ProviderName
            record=$_.RecordId
        }
    })
    ConvertTo-Json -InputObject $rows -Compress
} catch {
    if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { Write-Output "[]"; exit 0 }
    exit 2
}
