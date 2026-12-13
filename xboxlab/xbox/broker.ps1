# STUMF's Mods for Xbox - Xbox app sign-in broker (Windows only, experimental).
#
# Runs inside the Xbox app's own package (started by launch.ps1) so the Xbox app's sign-in library can sign requests
# for the account already signed in there. No password, token or cookie ever leaves this process or touches disk.
# It only signs requests for:
#   - this account's profile (one check at start-up),
#   - GTA VI's Title Hub entry for this account,
#   - GTA VI's Connected Storage for this account.
# It talks to STUMF over a named pipe that only the current Windows user can open, and exits when STUMF disconnects
# or after 60 seconds without a connection.
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^STUMF-Xbox-[0-9a-f]{32}$')][string]$PipeName,
    [Parameter(Mandatory = $true)][ValidatePattern('^[^"\r\n]+$')][string]$StateFile
)
$ErrorActionPreference = 'Stop'
$GtaTitleId = '2035456122'
$GtaScidSuffix = '7952987a'
$state = [ordered]@{ ready = $false; done = $false; stage = 'start' }
function Write-State { $script:state | ConvertTo-Json -Compress | Set-Content -LiteralPath $StateFile -Encoding UTF8 }

function Wait-Native($operation, $resultType) {
    $method = [System.WindowsRuntimeSystemExtensions].GetMethods() |
        Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 } |
        Select-Object -First 1
    $task = $method.MakeGenericMethod($resultType).Invoke($null, @($operation))
    if (-not $task.Wait(30000)) { throw 'The Xbox app did not answer in time' }
    return $task.Result
}

function Test-Url([string]$url) {
    if ($url -match '[\\#\s]' -or $url -match '\.\.|%2e|%2f|%5c|%00') { return $false }
    $parsed = $null
    if (-not [Uri]::TryCreate($url, [UriKind]::Absolute, [ref]$parsed)) { return $false }
    return $parsed.Scheme -eq 'https' -and $parsed.IsDefaultPort -and [string]::IsNullOrEmpty($parsed.UserInfo)
}

function Invoke-Signed([string]$method, [string]$url, $headers, [byte[]]$body) {
    $request = [Activator]::CreateInstance($tokenRequestType, [object[]]@($method, $url))
    $request.IgnoreTitleIdentity = $true
    if ($null -ne $body -and $body.Length -gt 0) {
        $buffer = [System.Runtime.InteropServices.WindowsRuntime.WindowsRuntimeBufferExtensions]::AsBuffer($body)
        $tokenRequestType.GetProperty('Body').SetValue($request, $buffer, $null)
    }
    $signed = Wait-Native ($user.GetTokenAndSignatureAsync($request)) $tokenResultType
    $message = New-Object System.Net.Http.HttpRequestMessage ([System.Net.Http.HttpMethod]::new($method)), $url
    try {
        if ($null -ne $body -and $body.Length -gt 0) { $message.Content = [System.Net.Http.ByteArrayContent]::new($body) }
        if ($null -ne $headers) {
            foreach ($p in $headers.PSObject.Properties) {
                $n = [string]$p.Name
                if ($n.ToLowerInvariant() -in @('authorization', 'signature', 'host', 'content-length', 'cookie')) { continue }
                if ($n.ToLowerInvariant() -eq 'content-type' -and $null -ne $message.Content) {
                    $message.Content.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse([string]$p.Value)
                } else { $null = $message.Headers.TryAddWithoutValidation($n, [string]$p.Value) }
            }
        }
        $null = $message.Headers.TryAddWithoutValidation('Authorization', [string]$signed.Token)
        if ($signed.Signature) { $null = $message.Headers.TryAddWithoutValidation('Signature', [string]$signed.Signature) }
        $response = $http.SendAsync($message).GetAwaiter().GetResult()
        try {
            $bytes = $response.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult()
            $kept = @{}
            foreach ($h in $response.Headers) {
                $k = $h.Key.ToLowerInvariant()
                if ($k -in @('etag', 'retry-after', 'x-err', 'x-xbl-lock-ext', 'ms-cv')) { $kept[$k] = ($h.Value -join ',') }
            }
            if ($response.Content.Headers.ContentType) { $kept['content-type'] = [string]$response.Content.Headers.ContentType }
            return @{ status = [int]$response.StatusCode; headers = $kept; body = [Convert]::ToBase64String($bytes) }
        } finally { $response.Dispose() }
    } finally { $message.Dispose() }
}

$pipe = $null; $http = $null; $manager = $null
try {
    $state.stage = 'load'
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    Add-Type -AssemblyName System.Net.Http
    $suffix = ', Microsoft.GamePlatform.Services, ContentType=WindowsRuntime'
    $initArgsType = [Type]::GetType('Microsoft.GamePlatform.Services.Identity.XboxAuthInitializationArgs' + $suffix, $true)
    $managerType = [Type]::GetType('Microsoft.GamePlatform.Services.Identity.XboxAuthManager' + $suffix, $true)
    $userType = [Type]::GetType('Microsoft.GamePlatform.Services.Identity.User' + $suffix, $true)
    $tokenRequestType = [Type]::GetType('Microsoft.GamePlatform.Services.Identity.TokenRequest' + $suffix, $true)
    $tokenResultType = [Type]::GetType('Microsoft.GamePlatform.Services.Identity.TokenRequestResult' + $suffix, $true)
    # The Xbox app's own client and title identity, as the Xbox app itself registers them.
    $initArgs = [Activator]::CreateInstance($initArgsType, [object[]]@('000000004424da1f', [uint32]704208617))
    $manager = [Activator]::CreateInstance($managerType, [object[]]@($initArgs))

    $state.stage = 'signin'
    $user = Wait-Native ($manager.TryAddDefaultUserSilentlyAsync()) $userType
    if ($null -eq $user -or -not [string]$user.XuidStr) { throw 'No account is signed in to the Xbox app' }
    $xuid = [string]$user.XuidStr

    $handler = [System.Net.Http.HttpClientHandler]::new()
    $handler.AllowAutoRedirect = $false; $handler.UseCookies = $false
    $http = [System.Net.Http.HttpClient]::new($handler)
    $http.Timeout = [TimeSpan]::FromSeconds(45)

    $state.stage = 'profile'
    $profile = Invoke-Signed 'GET' 'https://profile.xboxlive.com/users/me/profile/settings?settings=Gamertag' ([pscustomobject]@{ 'x-xbl-contract-version' = '2' }) $null
    if ($profile.status -ne 200) { throw ('Xbox Live refused the Xbox app sign-in (HTTP ' + $profile.status + ')') }
    $profileJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($profile.body)) | ConvertFrom-Json
    if ([string]$profileJson.profileUsers[0].id -ne $xuid) { throw 'The signed-in profile did not match' }
    $gamertag = [string]($profileJson.profileUsers[0].settings | Where-Object { $_.id -eq 'Gamertag' } | Select-Object -First 1).value

    $titleUrl = 'https://titlehub.xboxlive.com/users/xuid(' + $xuid + ')/titles/titleid(' + $GtaTitleId + ')/'
    $storageRoot = 'https://titlestorage.xboxlive.com/connectedstorage/users/xuid(' + $xuid + ')/scids/'

    $security = [System.IO.Pipes.PipeSecurity]::new()
    $security.SetAccessRuleProtection($true, $false)
    $me = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $security.AddAccessRule([System.IO.Pipes.PipeAccessRule]::new($me, [System.IO.Pipes.PipeAccessRights]::FullControl, 'Allow'))
    $pipe = [System.IO.Pipes.NamedPipeServerStream]::new($PipeName, 'InOut', 1, 'Byte', 'Asynchronous', 65536, 65536, $security)

    $state.stage = 'ready'; $state.ready = $true; $state.xuid = $xuid; $state.gamertag = $gamertag
    Write-State
    $wait = $pipe.WaitForConnectionAsync()
    if (-not $wait.Wait(60000)) { throw 'STUMF did not connect' }
    $reader = [IO.StreamReader]::new($pipe, [Text.UTF8Encoding]::new($false), $false, 65536, $true)
    $writer = [IO.StreamWriter]::new($pipe, [Text.UTF8Encoding]::new($false), 65536, $true)
    $writer.AutoFlush = $true
    while ($pipe.IsConnected) {
        $line = $reader.ReadLine()
        if ($null -eq $line) { break }
        $cmd = $line | ConvertFrom-Json
        if ($cmd.op -eq 'close') { $writer.WriteLine('{"closed":true}'); break }
        try {
            $url = [string]$cmd.url
            $method = ([string]$cmd.method).ToUpperInvariant()
            if (-not (Test-Url $url)) { throw 'Refused: unsafe address' }
            $isTitle = $method -eq 'GET' -and $url.StartsWith($titleUrl, [StringComparison]::Ordinal)
            $isStorage = $false
            if ($url.StartsWith($storageRoot, [StringComparison]::Ordinal)) {
                $scid = $url.Substring($storageRoot.Length).Split([char[]]@('/', '?'))[0].ToLowerInvariant()
                $isStorage = $scid -match '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' -and $scid.EndsWith($GtaScidSuffix)
            }
            if (-not ($isTitle -or $isStorage)) { throw 'Refused: only GTA VI storage for this account is allowed' }
            if ($method -notin @('GET', 'POST', 'PUT', 'DELETE')) { throw 'Refused: method' }
            if ($method -eq 'DELETE' -and $url -notmatch '/lock\?') { throw 'Refused: only the save lock may be released' }
            $body = if ($cmd.body) { [Convert]::FromBase64String([string]$cmd.body) } else { $null }
            $reply = Invoke-Signed $method $url $cmd.headers $body
        } catch {
            $e = $_.Exception
            while ($null -ne $e.InnerException) { $e = $e.InnerException }
            $text = [regex]::Replace([string]$e.Message, 'eyJ[A-Za-z0-9_.-]+|[A-Za-z0-9_+/=-]{48,}', '[redacted]')
            if ($text.Length -gt 240) { $text = $text.Substring(0, 240) }
            $reply = @{ error = $text }
        }
        $writer.WriteLine(($reply | ConvertTo-Json -Depth 6 -Compress))
    }
} catch {
    $e = $_.Exception
    while ($null -ne $e.InnerException) { $e = $e.InnerException }
    $state.error = [regex]::Replace([string]$e.Message, 'eyJ[A-Za-z0-9_.-]+|[A-Za-z0-9_+/=-]{48,}', '[redacted]')
} finally {
    if ($null -ne $pipe) { $pipe.Dispose() }
    if ($null -ne $http) { $http.Dispose() }
    if ($null -ne $manager) { try { $manager.Dispose() } catch {} }
    $state.done = $true
    try { Write-State } catch {}
}
