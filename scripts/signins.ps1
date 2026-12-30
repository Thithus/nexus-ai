# Fixed read-only query. Identifiers are replaced before returning data.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$accounts = @{}
$sources = @{}
function Get-LocalAlias($map, $prefix, $key) {
    if ([string]::IsNullOrWhiteSpace($key) -or $key -eq '-') { return '-' }
    if (-not $map.ContainsKey($key)) { $map[$key] = $prefix + ($map.Count + 1) }
    return $map[$key]
}
$filter = @{LogName='Security'; StartTime=(Get-Date).AddHours(-24); Id=@(4624,4625,4740,1102);
    ProviderName=@('Microsoft-Windows-Security-Auditing','Microsoft-Windows-Eventlog')}
try {
    $events = @(Get-WinEvent -FilterHashtable $filter -MaxEvents 200 -ErrorAction Stop)
    $rows = @(foreach ($entry in $events) {
        $fields = @{}
        $xml = [xml]$entry.ToXml()
        foreach ($field in $xml.Event.EventData.Data) {
            if ($null -ne $field) { $fields[$field.GetAttribute('Name')] = $field.InnerText }
        }
        $user = $fields['TargetUserName']
        if ($user -and $user -ne '-') { $user = "$($fields['TargetDomainName'])\$user" }
        $address = $fields['IpAddress']
        if (-not $address -or $address -eq '-') { $address = $fields['WorkstationName'] }
        [pscustomobject]@{
            record=[string]$entry.RecordId
            at=$entry.TimeCreated.ToUniversalTime().ToString('o')
            event=[string]$entry.Id
            account=(Get-LocalAlias $accounts 'U' $user)
            source=(Get-LocalAlias $sources 'S' $address)
            type=[string]$fields['LogonType']
        }
    })
    ConvertTo-Json -InputObject $rows -Compress
} catch {
    if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { Write-Output '[]'; exit 0 }
    exit 2
}
