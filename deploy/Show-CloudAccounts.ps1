param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$file = Join-Path $env:LOCALAPPDATA 'ChurchDX\afoccfmzrmhurxtklvxa\accounts.xml'
if (!(Test-Path -LiteralPath $file)) {
    throw '계정 정보가 없습니다. 처음 배포한 PC의 Windows 사용자 계정에서 열어 주세요.'
}
$credentials = @(Import-Clixml -LiteralPath $file)
$roles = [ordered]@{
    'member@example.test' = '일반 교인 · 교수님 시연 권장'
    'admin@example.test' = '관리자 · 관리 기능 시연'
    'youth-staff@example.test' = '청소년부 담당자'
    'young-adult-staff@example.test' = '청년부 담당자'
    'pending@example.test' = '승인 대기'
    'other-church@example.test' = '테스트교회 교인'
}
$lookup = @{}
foreach ($c in $credentials) {
    if ($c -isnot [PSCredential] -or $c.Password.Length -lt 12 -or !$roles.Contains($c.UserName)) { throw '계정 파일 확인이 필요합니다.' }
    $lookup[$c.UserName] = $c
}
if ($lookup.Count -ne 6) { throw '시연용 계정 6개를 확인할 수 없습니다.' }
if ($CheckOnly) { Write-Output '6 cloud credentials available'; return }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$form = New-Object System.Windows.Forms.Form
$form.Text = '휘경교회 DX · 클라우드 시연 계정'
$form.Font = New-Object System.Drawing.Font('Malgun Gothic',10)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.ClientSize = New-Object System.Drawing.Size(500,345)
$form.AutoScaleMode = 'Dpi'
function Add-AccountControl($Kind, $Content, $X, $Y, $Width, $Height) {
    $ui = New-Object ("System.Windows.Forms." + $Kind)
    $ui.Text = $Content
    $ui.SetBounds($X,$Y,$Width,$Height)
    $form.Controls.Add($ui)
    return $ui
}
$null = Add-AccountControl Label '클라우드 전용 계정 선택' 22 18 456 26
$choose = Add-AccountControl ComboBox '' 22 46 456 32
$choose.DropDownStyle = 'DropDownList'
$addresses = @($roles.Keys)
foreach ($email in $addresses) { $null=$choose.Items.Add($roles[$email]) }
$null = Add-AccountControl Label '이메일' 22 92 110 26
$emailBox = Add-AccountControl TextBox '' 22 118 456 32
$emailBox.ReadOnly = $true
$null = Add-AccountControl Label '비밀번호' 22 160 140 25
$passBox = Add-AccountControl TextBox '' 22 186 350 32
$passBox.ReadOnly = $true
$show = Add-AccountControl Button '보기' 380 183 98 33
$null = Add-AccountControl Label '실제 교회 문서는 올리지 마세요. 관리자 계정은 공유하지 마세요.' 22 236 460 45
$visit = Add-AccountControl Button '교회GPT 로그인 화면 열기' 22 285 456 40
$choose.Add_SelectedIndexChanged({
    $passBox.UseSystemPasswordChar = $true
    $show.Text = '보기'
    $emailBox.Text = $addresses[$choose.SelectedIndex]
    $passBox.Text = $lookup[$emailBox.Text].GetNetworkCredential().Password
})
$show.Add_Click({
    $passBox.UseSystemPasswordChar = !$passBox.UseSystemPasswordChar
    if ($passBox.UseSystemPasswordChar) { $show.Text='보기' } else { $show.Text='숨기기' }
})
$visit.Add_Click({
    Start-Process -FilePath 'https://hwigyeong-church-dx.sweetbowl1025.chatgpt.site/login' -WindowStyle Normal
})
$form.Add_Deactivate({$passBox.UseSystemPasswordChar=$true; $show.Text='보기'})
$choose.SelectedIndex=0
try { $null=$form.ShowDialog() } finally { $passBox.Clear(); $form.Dispose() }
