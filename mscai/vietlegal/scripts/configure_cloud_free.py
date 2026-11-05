"""Collect free-cloud secrets privately; never changes the local application's config."""
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from urllib.parse import urlparse, parse_qs, quote

ROOT = Path(__file__).resolve().parents[1]
STORAGE_KEYS = ('VIETLEGAL_S3_ENDPOINT','VIETLEGAL_S3_BUCKET','VIETLEGAL_S3_REGION',
                'VIETLEGAL_S3_ACCESS_KEY','VIETLEGAL_S3_SECRET_KEY')
COMMON_KEYS = ('VIETLEGAL_DATABASE_URL','VIETLEGAL_QDRANT_URL','VIETLEGAL_QDRANT_API_KEY',
               'VIETLEGAL_SERVICE_HOSTS','VIETLEGAL_SPACE_SECRET',*STORAGE_KEYS)


def hidden_input(label,optional=True):
    if os.name!='nt':return getpass.getpass(label+': ')
    # A native masked textbox supports Ctrl+V/paste reliably, unlike msvcrt.getwch getpass.
    # Only this local process receives the value; it never enters shell history or tool output.
    code=r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$form=New-Object Windows.Forms.Form
$form.Text='VietLegal - Nhap cau hinh rieng'
$form.Size=New-Object Drawing.Size(740,225)
$form.StartPosition='CenterScreen';$form.TopMost=$true
$label=New-Object Windows.Forms.Label
$label.Text=$env:VIETLEGAL_INPUT_LABEL
$label.Location=New-Object Drawing.Point(15,15);$label.Size=New-Object Drawing.Size(690,40)
$box=New-Object Windows.Forms.TextBox
$box.Location=New-Object Drawing.Point(15,65);$box.Size=New-Object Drawing.Size(580,28)
$box.UseSystemPasswordChar=$true;$box.ShortcutsEnabled=$true
$paste=New-Object Windows.Forms.Button
$paste.Text='Dan';$paste.Location=New-Object Drawing.Point(610,63)
$paste.Add_Click({$box.Text=[Windows.Forms.Clipboard]::GetText();$box.Focus()})
$ok=New-Object Windows.Forms.Button
$ok.Text='Tiep tuc';$ok.Location=New-Object Drawing.Point(500,125);$ok.DialogResult='OK'
if ($env:VIETLEGAL_INPUT_REQUIRED -eq 'true') {
 $ok.Enabled=$false
 $box.Add_TextChanged({$ok.Enabled=$box.Text.Length -gt 0})
}
$cancel=New-Object Windows.Forms.Button
$cancel.Text='Huy';$cancel.Location=New-Object Drawing.Point(610,125);$cancel.DialogResult='Cancel'
$form.AcceptButton=$ok;$form.CancelButton=$cancel
$form.Controls.AddRange(@($label,$box,$paste,$ok,$cancel))
$form.Add_Shown({$box.Focus()})
if ($form.ShowDialog() -eq 'OK') {[Console]::Write($box.Text);$form.Dispose();exit 0}
$form.Dispose();exit 3
'''
    result=subprocess.run(['powershell.exe','-NoProfile','-STA','-Command',code],
        env={**os.environ,'VIETLEGAL_INPUT_LABEL':label+(' (Enter de giu gia tri cu/bo qua)' if optional else ' (bat buoc, khong de trong)'),
             'VIETLEGAL_INPUT_REQUIRED':'false' if optional else 'true'},
        capture_output=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise KeyboardInterrupt('Configuration entry cancelled')
    return result.stdout


def validate(values, require_all=False):
    required = (*COMMON_KEYS, 'VIETLEGAL_HF_SPACE', 'VIETLEGAL_HF_TOKEN', 'VIETLEGAL_PUBLIC_ORIGINS')
    missing = [k for k in required if not values.get(k)]
    if require_all and missing:
        raise ValueError('Missing cloud settings: '+', '.join(missing))
    dsn = values.get('VIETLEGAL_DATABASE_URL')
    if dsn:
        db = urlparse(dsn)
        if db.scheme not in {'postgresql','postgres'} or db.hostname in {'localhost','127.0.0.1',None}:
            raise ValueError('Cloud migration requires a remote PostgreSQL project')
        if db.port == 6543:
            raise ValueError('Use direct/session PostgreSQL, not transaction pooler :6543')
        if parse_qs(db.query).get('sslmode', [''])[0] not in {'require','verify-full'}:
            raise ValueError('Cloud PostgreSQL requires SSL')
    for key in ('VIETLEGAL_QDRANT_URL','VIETLEGAL_S3_ENDPOINT'):
        if not values.get(key):
            continue
        url = urlparse(values[key])
        if (url.scheme != 'https' or not url.hostname or url.username or url.password
                or url.hostname in {'localhost','127.0.0.1'} or url.query or url.fragment):
            raise ValueError(key+' must be a remote HTTPS service URL without credentials/query')
    if values.get('VIETLEGAL_HF_SPACE') and not re.fullmatch(r'[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*', values['VIETLEGAL_HF_SPACE']):
        raise ValueError('HF Space must be owner/name, not a browser URL')
    if values.get('VIETLEGAL_HF_TOKEN') and not values['VIETLEGAL_HF_TOKEN'].startswith('hf_'):
        raise ValueError('Use an HF access token, not an account password')
    for origin in values.get('VIETLEGAL_PUBLIC_ORIGINS','').split(','):
        if not origin:
            continue
        parsed = urlparse(origin)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.path not in {'','/'} or parsed.query or parsed.fragment:
            raise ValueError('Frontend origin must be HTTPS without /vietlegal')
    if values.get('VIETLEGAL_SPACE_SECRET') and len(values['VIETLEGAL_SPACE_SECRET']) < 32:
        raise ValueError('Space signing key is too short')
    return missing


def main():
    directory = ROOT/'data/runtime/cloud-private'
    directory.mkdir(parents=True, exist_ok=True)
    file = directory/'cloud-config.json'
    values = json.loads(file.read_text(encoding='utf-8')) if file.exists() else {}
    print('Cau hinh demo Free. Khong gui ma vao chat. Enter giu gia tri cu/bo qua muc chua co.')
    for key,label,hidden in [
        ('VIETLEGAL_DATABASE_URL','Supabase URI: Session pooler :5432, sslmode=require',True),
        ('VIETLEGAL_QDRANT_URL','Qdrant Free cluster URL',False),
        ('VIETLEGAL_QDRANT_API_KEY','Qdrant database API key',True),
        ('VIETLEGAL_HF_SPACE','HF Space owner/name (vd sondthe200221/vietlegal-demo)',False),
        ('VIETLEGAL_HF_TOKEN','HF token co quyen READ Space',True),
        ('VIETLEGAL_S3_ENDPOINT','Private Storage S3 endpoint',False),
        ('VIETLEGAL_S3_BUCKET','Private bucket name',False),
        ('VIETLEGAL_S3_REGION','Storage region (Supabase: project region; R2: auto)',False),
        ('VIETLEGAL_S3_ACCESS_KEY','Storage S3 access key',True),
        ('VIETLEGAL_S3_SECRET_KEY','Storage S3 secret key',True),
        ('VIETLEGAL_PUBLIC_ORIGINS','Origin UI Render (https://...onrender.com, khong /vietlegal)',False),
    ]:
        value = (hidden_input(label) if hidden else input(label+': ')).strip()
        if key=='VIETLEGAL_DATABASE_URL' and '[YOUR-PASSWORD]' in value:
            password=hidden_input('Mat khau database de thay cho [YOUR-PASSWORD]')
            value=value.replace('[YOUR-PASSWORD]',quote(password,safe=''))
        if key=='VIETLEGAL_DATABASE_URL' and value and 'sslmode' not in parse_qs(urlparse(value).query):
            value+=('&' if '?' in value else '?')+'sslmode=require'
        if value:
            values[key] = value
    values.setdefault('VIETLEGAL_SPACE_SECRET', secrets.token_urlsafe(48))
    values['VIETLEGAL_SERVICE_HOSTS'] = ','.join(filter(None, [urlparse(values.get('VIETLEGAL_QDRANT_URL','')).hostname]))
    values['VIETLEGAL_COOKIE_SECURE'] = 'true'
    values['VIETLEGAL_ALLOW_REGISTRATION'] = 'false'
    missing = validate(values)
    file.write_text(json.dumps(values,indent=2),encoding='utf-8')
    hf = {k:values[k] for k in COMMON_KEYS if values.get(k)}
    render = {k:v for k,v in values.items() if k.startswith('VIETLEGAL_')}
    for name,group in [('huggingface.env',hf),('render-api.env',render)]:
        if any('\n' in v or '\r' in v for v in group.values()):
            raise ValueError('Environment values must be single-line')
        (directory/name).write_text(''.join(k+'='+v+'\n' for k,v in sorted(group.items())),encoding='utf-8')
    print('Da luu kin tai:',directory)
    print('Khong dua thu muc nay len GitHub/Space hoac gui vao chat.')
    print('Cac ten bien con thieu:',', '.join(missing) if missing else 'Khong')
    print('private-config.json cua ban local khong bi thay doi.')


if __name__=='__main__':
    main()
