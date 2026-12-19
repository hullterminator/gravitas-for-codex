[CmdletBinding()]
param(
    [switch]$IncludeAgentsMd,
    [string]$CodexHome = $(if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" })
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsDst = Join-Path $CodexHome "skills"

New-Item -ItemType Directory -Force -Path $SkillsDst | Out-Null

foreach ($skill in @("gravitas", "gravitas-highstakes")) {
    $src = Join-Path $RepoRoot "skills\$skill"
    $dst = Join-Path $SkillsDst $skill
    if (Test-Path $dst) {
        Remove-Item -Recurse -Force $dst
    }
    Copy-Item -Recurse -Force $src $dst
    Write-Host "Installed skill: $dst"
}

if ($IncludeAgentsMd) {
    $srcAgents = Join-Path $RepoRoot "AGENTS.md"
    $dstAgents = Join-Path $CodexHome "AGENTS.md"
    $content = Get-Content $srcAgents -Raw
    if (Test-Path $dstAgents) {
        $existing = Get-Content $dstAgents -Raw
        if ($existing -match "GRAVITAS Engineering Reliability Invariants") {
            Write-Host "AGENTS.md already contains GRAVITAS invariants: $dstAgents"
        } else {
            Copy-Item $dstAgents "$dstAgents.bak" -Force
            Add-Content -Path $dstAgents -Value "`n$content" -Encoding UTF8
            Write-Host "Appended GRAVITAS invariants to $dstAgents (backup at $dstAgents.bak)"
        }
    } else {
        Copy-Item $srcAgents $dstAgents -Force
        Write-Host "Installed global AGENTS.md: $dstAgents"
    }
}

Write-Host "Done. Run: python `"$SkillsDst\gravitas\scripts\gravitas_cli.py`" doctor"
