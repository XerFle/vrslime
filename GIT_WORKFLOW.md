# Git Workflow

## Purpose
This repository currently uses two remotes:

- `origin`: official SlimeVR upstream
- `mine`: personal fork / personal backup repo

This file documents the intended workflow so future work can continue without rethinking the remote layout.

## Current Remote Layout
Check current remotes:

```powershell
cd D:\vrslime\SlimeVR-Server
git remote -v
```

Expected result:

- `origin -> https://github.com/SlimeVR/SlimeVR-Server.git`
- `mine -> https://github.com/XerFle/vrslime.git`

## Mental Model
- Read official history and updates from `origin`
- Do your own work locally on branches in this clone
- Push your own work to `mine`

This means:
- `origin` is your upstream source of truth
- `mine` is where your custom work is published

## Basic Daily Commands
See current branch:

```powershell
git branch --show-current
```

See local status:

```powershell
git status
```

See remotes:

```powershell
git remote -v
```

See recent history:

```powershell
git log --oneline --graph --decorate -n 20
```

## Fetch Official Updates
Fetch latest official branches and tags:

```powershell
git fetch origin --tags
```

See what changed upstream:

```powershell
git log --oneline HEAD..origin/main
```

See branch graph:

```powershell
git log --oneline --graph --decorate --all -n 30
```

## Push Your Work To Your Repo
Push current branch to your own repo:

```powershell
git push --progress mine HEAD
```

If the branch does not exist yet on `mine`:

```powershell
git push --progress -u mine HEAD
```

Push local `main` explicitly:

```powershell
git push --progress mine main
```

## Recommended Development Flow
### Option A: Keep custom work on `main`
This is the simplest flow if you are the only active developer.

1. Fetch official updates:
```powershell
git fetch origin --tags
```

2. Review local changes:
```powershell
git status
git log --oneline --graph --decorate --all -n 20
```

3. Commit your work:
```powershell
git add <files>
git commit -m "your message"
```

4. Push to your repo:
```powershell
git push --progress mine main
```

### Option B: Use feature branches
This is cleaner for larger work such as the upcoming nRF firmware work.

Create a branch:

```powershell
git switch -c feature/nrf-bridge
```

Commit normally:

```powershell
git add <files>
git commit -m "Start nRF bridge workspace"
```

Push branch to your repo:

```powershell
git push --progress -u mine feature/nrf-bridge
```

## How To Compare Your Work Against Official
See local commits not in official `main`:

```powershell
git log --oneline origin/main..HEAD
```

See official commits not in your current branch:

```powershell
git log --oneline HEAD..origin/main
```

See file differences:

```powershell
git diff origin/main..HEAD
```

See commit graph of both:

```powershell
git log --oneline --graph --decorate origin/main mine/main HEAD -n 40
```

## How To Sync Official Updates Into Your Work
If you want your local `main` to include the newest official changes:

1. Fetch upstream:
```powershell
git fetch origin --tags
```

2. Switch to `main`:
```powershell
git switch main
```

3. Make sure working tree is clean:
```powershell
git status
```

4. Rebase your local `main` onto official `main`:
```powershell
git rebase origin/main
```

If there are conflicts:

```powershell
git status
```

Fix files, then:

```powershell
git add <resolved files>
git rebase --continue
```

If you want to abandon the rebase:

```powershell
git rebase --abort
```

5. Push updated result to your repo:
```powershell
git push --progress mine main
```

## How To Update A Feature Branch After Official Changes
Example branch: `feature/nrf-bridge`

```powershell
git fetch origin --tags
git switch feature/nrf-bridge
git rebase origin/main
git push --progress --force-with-lease mine feature/nrf-bridge
```

Use `--force-with-lease` only after a rebase on your own branch.

## Safe Commands
These are the normal safe commands for this repo:

```powershell
git status
git add <files>
git commit -m "message"
git fetch origin --tags
git log --oneline --graph --decorate --all -n 30
git diff
git diff --cached
git push --progress mine HEAD
git rebase origin/main
```

## Commands To Avoid Unless You Explicitly Mean It
Do not casually use these:

```powershell
git reset --hard
git checkout -- <file>
git push --force
```

Reason:
- this repo may contain local custom work
- you may have generated helper scripts and handoff docs
- destructive commands can wipe those changes quickly

If you must rewrite history on your own branch, prefer:

```powershell
git push --force-with-lease
```

## Current Custom Files Added In This Clone
These files are custom additions and should not be lost:

- `CODEX_HANDOFF.md`
- `LOCAL_DEV_COMMANDS.md`
- `GIT_WORKFLOW.md`
- `tools/pc_bridge_sim.py`
- `tools/run_pc_bridge_demo.ps1`

## About The Official SlimeVR History
Yes, the official history is preserved.

Because this repository was cloned from the official SlimeVR repo and then pushed to `mine`, your GitHub repo contains:

- the official commit history
- your additional local commits on top

You can inspect it locally with:

```powershell
git log --oneline --decorate -n 20
```

And compare your custom commit range with:

```powershell
git log --oneline origin/main..mine/main
```

## Suggested Next Workflow For The nRF Phase
For upcoming `nRF52840` work, prefer a dedicated branch:

```powershell
git switch -c feature/nrf-firmware-setup
```

Then push it:

```powershell
git push --progress -u mine feature/nrf-firmware-setup
```

This keeps:
- `main` closer to upstream
- hardware/firmware work isolated
- rebasing easier later

## Quick Reference
Fetch official:

```powershell
git fetch origin --tags
```

See your custom commits:

```powershell
git log --oneline origin/main..HEAD
```

Push current branch to your repo:

```powershell
git push --progress mine HEAD
```

Start a new feature branch:

```powershell
git switch -c feature/my-work
git push --progress -u mine feature/my-work
```
