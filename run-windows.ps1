$ErrorActionPreference = 'Stop'
$secureKey = Read-Host '请输入新的 DashScope API Key（输入不会显示）' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try {
    $env:DASHSCOPE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $env:QWEN_MODEL = 'qwen-plus'
    python .\app.py
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    Remove-Item Env:\DASHSCOPE_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:\QWEN_MODEL -ErrorAction SilentlyContinue
}
