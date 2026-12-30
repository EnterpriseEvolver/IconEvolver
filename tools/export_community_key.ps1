#requires -Version 7.4
# Run interactively in the original owner's Windows profile.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$homeDir = Join-Path $env:LOCALAPPDATA 'IconEvolver/Backups/Community'
$destination = Join-Path $homeDir 'Transfer/IconEvolver-Recovery-v1.bin'
if (Test-Path -LiteralPath $destination) { throw 'Encrypted transfer copy exists. Verify or move it before creating another.' }

function Export-CommunityKey([byte[]]$passwordBytes) {
    $encrypted = [IO.File]::ReadAllBytes((Join-Path $homeDir 'owner-v1.dpapi'))
    $keyData = [Security.Cryptography.ProtectedData]::Unprotect(
        $encrypted, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
    $rsa = [Security.Cryptography.RSA]::Create()
    try {
        $used = 0
        $rsa.ImportPkcs8PrivateKey($keyData, [ref]$used)
        if ($used -ne $keyData.Length -or $rsa.KeySize -ne 3072) { throw 'Unexpected key' }
        $pbe = [Security.Cryptography.PbeParameters]::new(
            [Security.Cryptography.PbeEncryptionAlgorithm]::Aes256Cbc,
            [Security.Cryptography.HashAlgorithmName]::SHA256, 1000000)
        $encoded = $rsa.ExportEncryptedPkcs8PrivateKey($passwordBytes, $pbe)
        $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destination))
        $outFile = [IO.File]::Open($destination, 'CreateNew', 'Write', 'None')
        try {
            $outFile.Write($encoded, 0, $encoded.Length)
            $outFile.Flush($true)
        } finally { $outFile.Dispose() }
    } finally {
        [Array]::Clear($keyData)
        $rsa.Dispose()
    }
}

$form = [Windows.Forms.Form]::new()
$form.Text = 'IconEvolver | Protect offline copy'
$form.StartPosition = 'CenterScreen'
$form.TopMost = $true
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.AutoSize = $true
$grid = [Windows.Forms.FlowLayoutPanel]::new()
$grid.FlowDirection = 'TopDown'
$grid.WrapContents = $false
$grid.AutoSize = $true
$grid.Padding = [Windows.Forms.Padding]::new(16)
$form.Controls.Add($grid)
function Add-Note($message) {
    $label = [Windows.Forms.Label]::new()
    $label.AutoSize = $true
    $label.Text = $message
    $grid.Controls.Add($label)
    return $label
}
function Add-Masked($message) {
    $null = Add-Note $message
    $box = [Windows.Forms.TextBox]::new()
    $box.UseSystemPasswordChar = $true
    $box.MaxLength = 128
    $box.Width = 470
    $grid.Controls.Add($box)
    return $box
}
$null = Add-Note 'Use a unique passphrase of 20+ characters. Save it separately from the file.'
$first = Add-Masked 'New offline passphrase'
$second = Add-Masked 'Confirm passphrase'
$note = Add-Note 'Creates one encrypted file in the local Community transfer folder.'
$save = [Windows.Forms.Button]::new()
$save.AutoSize = $true
$save.Text = 'Create encrypted copy'
$grid.Controls.Add($save)
$form.AcceptButton = $save
$save.Add_Click({
    if ($first.Text.Trim().Length -lt 20 -or $first.Text -cne $second.Text) {
        $note.Text = 'Use at least 20 characters and enter the same passphrase twice.'
        return
    }
    $form.DialogResult = 'OK'
})
try {
    if ($form.ShowDialog() -ne 'OK') { throw 'Export cancelled' }
    $pass = [Text.Encoding]::UTF8.GetBytes($first.Text)
    $first.Clear()
    $second.Clear()
    try { Export-CommunityKey $pass } finally { [Array]::Clear($pass) }
    'Encrypted copy created. Verify it before relying on it.'
} finally { $form.Dispose() }
