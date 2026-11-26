param([Parameter(Mandatory=$true)][string]$Plano)
$ErrorActionPreference='Stop'
$plan=Get-Content -LiteralPath $Plano -Raw | ConvertFrom-Json
$phase='validar o destino'
function LongPath([string]$path) {
    if($path.StartsWith('\\?\')){return $path}
    if($path.StartsWith('\\')){return '\\?\UNC\'+$path.TrimStart('\')}
    return '\\?\'+$path
}
try {
    $target=[IO.Path]::GetFullPath($plan.pasta).TrimEnd('\')
    if ($target -eq [IO.Path]::GetPathRoot($target).TrimEnd('\') -or $target -eq $HOME -or $target.Length -lt 8) { throw 'Destino invalido.' }
    if ((Get-Item -LiteralPath $target).LinkType -in @('Junction','SymbolicLink')) { throw 'Destino vinculado recusado.' }
    if ((Get-Content -LiteralPath (Join-Path $target '.desinstalacao_token') -Raw).Trim() -ne $plan.token) { throw 'Token de limpeza invalido.' }
    $parent=Get-Process -Id $plan.pid -ErrorAction SilentlyContinue
    if ($parent) { $parent.WaitForExit() }
    Set-Location -LiteralPath $env:TEMP
    # Não percorre junções. Remove somente o vínculo, nunca seu destino.
    $pending=New-Object 'System.Collections.Generic.Stack[string]';$pending.Push($target)
    $files=New-Object 'System.Collections.Generic.List[System.IO.FileInfo]'
    while($pending.Count -gt 0) {
        $folder=$pending.Pop()
        $phase='enumerar pasta ('+$folder.Length+' caracteres)'
        foreach($item in (Get-ChildItem -LiteralPath (LongPath $folder) -Force)) {
            if($item.LinkType -in @('Junction','SymbolicLink')) {
                $phase='remover apenas um vinculo ('+$item.FullName.Length+' caracteres)'
                if($item.PSIsContainer){[IO.Directory]::Delete((LongPath $item.FullName),$false)}else{[IO.File]::Delete((LongPath $item.FullName))}
            } elseif($item.PSIsContainer) {$pending.Push($item.FullName)} else {$files.Add($item)}
        }
    }
    if ($plan.sobrescrever) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
public static class RhidLinks {
 [StructLayout(LayoutKind.Sequential)] public struct Info {
  public uint Attributes, CreationLow, CreationHigh, AccessLow, AccessHigh, WriteLow, WriteHigh;
  public uint Volume, SizeHigh, SizeLow, Links, IndexHigh, IndexLow;
 }
 [DllImport("kernel32.dll", SetLastError=true)] public static extern bool GetFileInformationByHandle(SafeFileHandle handle, out Info info);
}
'@
        $rng=[Security.Cryptography.RandomNumberGenerator]::Create();$buffer=New-Object byte[] 65536
        foreach ($file in $files) {
            $phase='sobrescrever arquivo regular'
            $inspect=[IO.File]::Open((LongPath $file.FullName),[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
            try {
                $before=New-Object RhidLinks+Info
                if(-not [RhidLinks]::GetFileInformationByHandle($inspect.SafeFileHandle,[ref]$before)){throw 'Falha ao verificar vinculos do arquivo.'}
                if($before.Links -gt 1){continue}
            } finally {$inspect.Dispose()}
            [IO.File]::SetAttributes((LongPath $file.FullName),($file.Attributes -band (-bnot [IO.FileAttributes]::ReadOnly)))
            $stream=[IO.File]::Open((LongPath $file.FullName),[IO.FileMode]::Open,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try {
                $info=New-Object RhidLinks+Info
                if(-not [RhidLinks]::GetFileInformationByHandle($stream.SafeFileHandle,[ref]$info)){throw 'Falha ao verificar vinculos do arquivo.'}
                if($info.Links -gt 1){continue}
                $remaining=$stream.Length;while($remaining -gt 0) { $rng.GetBytes($buffer);$n=[int][Math]::Min($remaining,$buffer.Length);$stream.Write($buffer,0,$n);$remaining-=$n };$stream.Flush($true)
            } finally { $stream.Dispose() }
        }
        $rng.Dispose()
    }
    if ($plan.chave) {
        $phase='remover a chave externa confirmada'
        $key=[IO.Path]::GetFullPath($plan.chave)
        if ([IO.Path]::GetExtension($key) -ne '.key') { throw 'Arquivo de chave invalido.' }
        if ((Get-Item -LiteralPath $key).LinkType -in @('Junction','SymbolicLink')) { throw 'Chave vinculada recusada.' }
        if ($plan.sobrescrever) {
            $stream=[IO.File]::Open((LongPath $key),[IO.FileMode]::Open,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try {$info=New-Object RhidLinks+Info;if(-not [RhidLinks]::GetFileInformationByHandle($stream.SafeFileHandle,[ref]$info)){throw 'Falha ao verificar chave.'};if($info.Links -eq 1){$bytes=New-Object byte[] ([int]$stream.Length);$random=[Security.Cryptography.RandomNumberGenerator]::Create();$random.GetBytes($bytes);$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true);$random.Dispose()}} finally {$stream.Dispose()}
        }
        Remove-Item -LiteralPath $key -Force
    }
    for($attempt=0;$attempt -lt 10;$attempt++) {
        $phase='remover a pasta da aplicacao'
        try { Remove-Item -LiteralPath (LongPath $target) -Recurse -Force; break } catch { if($attempt -eq 9){throw};Start-Sleep -Seconds 1 }
    }
    'Pasta da aplicacao removida. Arquivos com multiplos links nao foram sobrescritos. Nao houve limpeza de espaco livre nem de snapshots/backups externos.' | Set-Content -LiteralPath $plan.log
} catch { ('Limpeza nao concluida. Tipo: '+$_.Exception.GetType().Name+'. Etapa: '+$phase+'. Linha: '+$_.InvocationInfo.ScriptLineNumber+'. Pasta: '+$plan.pasta) | Set-Content -LiteralPath $plan.log;exit 1 }
