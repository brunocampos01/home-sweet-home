# My skills

Use [classify-and-filter-email](classify-and-filter-email/SKILL.md) to label Gmail conversations and manage permanent filters. For example, attach a screenshot and ask `$classify-and-filter-email marque esta conversa como master e crie um filtro para as próximas respostas`.

### Install from this checkout

Link the skill directory so edits to the skill and [Gmail rules](../../gmail/rules.json) stay together. From the repository root in Windows PowerShell, run the following once for Codex.

```powershell
$skillName = 'classify-and-filter-email'
$source = (Resolve-Path "ai/my_skills/$skillName").Path
$skills = if ($env:CODEX_HOME) { Join-Path $env:CODEX_HOME 'skills' } else { Join-Path $HOME '.codex/skills' }
New-Item -ItemType Directory -Path $skills -Force | Out-Null
$destination = Join-Path $skills $skillName
if (-not (Test-Path -LiteralPath $destination)) {
    New-Item -ItemType Junction -Path $destination -Target $source
}
```

For Claude Code, use `$HOME/.claude/skills` as the destination directory. On macOS or Linux, use a symbolic link to the same source directory. See [Gmail filters](../../README.md#gmail-filters) for OAuth setup.
