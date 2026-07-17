# Vault Sync — Welcome

This is a placeholder note. Once `sync-obsidian-notes.sh` pulls real content from
`dsm-notes-01:~/obsidian-vault`, real notes will replace this file automatically.

## What happens on sync
- rsync mirrors every `.md` file from the vault into `notes/`
- `generate_site.py` re-renders each one to HTML
- this index rebuilds itself
