"""Read one user-pointed Windows accessibility element."""
import base64
import json
import subprocess

LABELS = [
    ('App No', 'Application Number'), ('MBI Code',), ('Full Name',), ('Gender',),
    ('DOB', 'Date Of Birth'), ('Marital Status',), ('State',), ('District',),
    ('Taluk',), ('Pincode', 'Pin Code'), ('House Type',), ('RAI Code',),
    ('Mother Tongue',), ('Religion',), ('Cast', 'Caste'), ('SubCast', 'Sub Caste'),
    ('Nakshatra',), ('Rashi',), ('Pada',)
]

def parse_panel(text):
    import re
    aliases = {alias.casefold(): names[0] for names in LABELS for alias in names}
    result = {}
    for line in text.splitlines():
        match = re.match(r'^\s*([^:\n]+?)\s*:\s*(.*?)\s*$', line)
        if match:
            label = aliases.get(match.group(1).strip().casefold())
            if label and match.group(2) and label not in result:
                result[label] = match.group(2)
    return result

def read_at_point(x, y):
    # UI Automation is available in Windows PowerShell. Read only the pointed
    # element and refuse password elements.
    script = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName WindowsBase
$p = [System.Windows.Point]::new(XVALUE, YVALUE)
$el = [System.Windows.Automation.AutomationElement]::FromPoint($p)
if ($null -eq $el -or $el.Current.IsPassword) { throw 'Password or unavailable element.' }
$pattern = $null
if ($el.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$pattern)) {
    $value = $pattern.DocumentRange.GetText(20000)
} else {
    $value = $el.Current.Name
}
@{text = $value} | ConvertTo-Json -Compress
""".replace('XVALUE', str(int(x))).replace('YVALUE', str(int(y)))
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    proc = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                          capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise RuntimeError('Windows could not read this accessibility element.')
    return json.loads(proc.stdout.decode('utf-8-sig'))['text'] or ''

def cursor_point():
    import ctypes
    from ctypes import wintypes
    point = wintypes.POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
        raise RuntimeError('Could not read the pointer position.')
    return point.x, point.y
