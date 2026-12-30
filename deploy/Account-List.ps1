$ErrorActionPreference='Stop'
. "$PSScriptRoot\Show-CloudAccounts.ps1" -CheckOnly
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$win = New-Object Windows.Forms.Form
$win.Text = '교회GPT · 클라우드 로그인 계정 정리'
$win.StartPosition='CenterScreen'
$win.ClientSize=New-Object Drawing.Size(875,390)
$win.Font=New-Object Drawing.Font('Malgun Gothic',10)
$win.AutoScaleMode='Dpi'
function Add-ListField($kind,$caption,$x,$y,$width) {
    $field=New-Object ("Windows.Forms."+$kind)
    $field.SetBounds($x,$y,$width,32)
    $field.Text=$caption
    $win.Controls.Add($field)
    return $field
}
$null=Add-ListField Label '권한' 18 16 170
$null=Add-ListField Label '로그인 이메일' 194 16 290
$null=Add-ListField Label '비밀번호' 492 16 265
$rows=@()
$y=48
foreach($address in (@('admin@example.test')+@($roles.Keys | Where-Object {$_ -ne 'admin@example.test'}))) {
    $role=$roles[$address].Split('·')[0].Trim()
    if($role -eq '승인 대기'){$role='승인 대기 (접근 제한)'}
    $null=Add-ListField Label $role 18 ($y+3) 175
    $id=Add-ListField TextBox $address 194 $y 290
    $id.ReadOnly=$true
    $pw=Add-ListField TextBox '' 492 $y 284
    $pw.ReadOnly=$true
    $pw.UseSystemPasswordChar=$true
    $pw.Text=$lookup[$address].GetNetworkCredential().Password
    $btn=Add-ListField Button '보기' 786 ($y-3) 72
    $btn.Tag=$pw
    $btn.Add_Click({
        $this.Tag.UseSystemPasswordChar=!$this.Tag.UseSystemPasswordChar
        if($this.Tag.UseSystemPasswordChar){$this.Text='보기'}else{$this.Text='숨기기'}
    })
    $rows+=$btn
    $y+=46
}
$win.Add_Deactivate({foreach($b in $rows){$b.Tag.UseSystemPasswordChar=$true;$b.Text='보기'}})
$null=Add-ListField Label '교수님께는 일반 교인 계정만 공유하세요. 관리자 계정은 직접 시연할 때 사용하세요.' 18 340 830
try {$null=$win.ShowDialog()} finally {foreach($b in $rows){$b.Tag.Clear()};$win.Dispose()}
