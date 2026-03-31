# CLAUDE.md — AI Assistant Guide for ai-labs-claude-skills

This file provides context for AI assistants (Claude, Copilot, etc.) working in this repository. Read it before making any changes.

---

## Project Overview

**ai-labs-claude-skills** is a monorepo that packages reusable "skills" for Claude AI. Each skill is a focused, self-contained npm package providing instructions, scripts, assets, and templates that extend Claude's capabilities for specific automation tasks (Docker, SEO, CI/CD, document generation, etc.).

When a consuming project runs `npm install ai-labs-claude-skills`, the postinstall hook copies all skills into that project's `.claude/skills/` directory, making them available to Claude Code.

**Package name:** `ai-labs-claude-skills`
**Version:** 2.0.0
**License:** MIT
**Node.js requirement:** >= 18
**Module system:** ES Modules (`"type": "module"` in package.json)

---

## Repository Structure

```
ai-labs-claude-skills/
├── packages/
│   └── skills/               # 24 skill packages (source of truth)
│       ├── brand-analyzer/
│       ├── business-analytics-reporter/
│       ├── business-document-generator/
│       ├── cicd-pipeline-generator/
│       ├── codebase-documenter/
│       ├── csv-data-visualizer/
│       ├── data-analyst/
│       ├── docker-containerization/
│       ├── document-skills/
│       ├── finance-manager/
│       ├── frontend-enhancer/
│       ├── nutritional-specialist/
│       ├── personal-assistant/
│       ├── pitch-deck/
│       ├── research-paper-writer/
│       ├── resume-manager/
│       ├── script-writer/
│       ├── seo-optimizer/
│       ├── social-media-generator/
│       ├── startup-validator/
│       ├── storyboard-manager/
│       ├── tech-debt-analyzer/
│       ├── test-specialist/
│       └── travel-planner/
├── dist/                     # Build output — copy of packages/skills/ (do not edit directly)
├── create-packages.js        # Generates missing package.json files for all skills
├── generate-index-files.js   # Generates missing index.js entry points for all skills
├── generate-package-jsons.mjs# Alternative package.json generator (ES module version)
├── install-skills.mjs        # Postinstall hook: copies dist/skills → .claude/skills/
├── package.json              # Root manifest; defines workspaces and npm scripts
├── ReadMe.md                 # Public-facing documentation
└── LICENSE                   # MIT
```

### Skill Package Structure

Every skill follows this layout:

```
skill-name/
├── SKILL.md          # Required — defines the skill for Claude (YAML frontmatter + docs)
├── index.js          # Required — ES module entry point (auto-generated stub if missing)
├── package.json      # Required — scoped npm package definition
├── scripts/          # Executable tools used by the skill
│   ├── *.sh          # Bash scripts (kebab-case names)
│   └── *.py          # Python scripts (snake_case names)
├── assets/           # Templates, configs, and example files
│   ├── templates/
│   ├── examples/
│   └── *.{yml,json,md,conf}
└── references/       # Knowledge base / methodology documents (*.md)
```

---

## Key Files Explained

### `SKILL.md` (in each skill — most important file)

The primary artifact consumed by Claude. Must have YAML frontmatter at the top:

```markdown
---
name: skill-name
description: One-paragraph description that Claude uses to decide when to trigger this skill.
---

# Skill Title

## Overview
...

## When to Use This Skill
Trigger phrases / user intent patterns.

## Workflow
Step-by-step instructions Claude follows.
```

- The `description` field determines how Claude selects the skill — write it to match realistic user requests.
- Workflows should be concrete, with command examples and file references.

### `index.js` (in each skill)

Auto-generated ES module stub. Actual skill logic lives in `SKILL.md` and `scripts/`; this file exists to satisfy npm package requirements.

```js
export default async function skill_name(input) {
  console.log("Running skill: skill-name");
  return { message: "Skill executed successfully!", input };
}
```

### `install-skills.mjs` (root)

Postinstall hook that copies `dist/skills/` → `<host-project>/.claude/skills/`. When running inside `node_modules`, it also self-deletes the package directory after 1.5 seconds to keep `node_modules` clean.

---

## npm Scripts

| Command | What it does |
|---|---|
| `npm run build` | Copies `packages/skills/` → `dist/skills/` |
| `npm run gen:pkg` | Generates `package.json` for any skill missing one |
| `npm run gen:index` | Generates `index.js` stub for any skill missing one |
| `npm run gen` | Alternative package.json generation (ES module version) |
| `npm test` | Runs `npm test` across all workspaces (no test framework configured yet) |
| `npm install` | Triggers postinstall which copies skills to `.claude/skills/` |

**Build order when adding a new skill:**
1. Create the skill folder with `SKILL.md`
2. Run `npm run gen:pkg` to generate `package.json`
3. Run `npm run gen:index` to generate `index.js`
4. Run `npm run build` to copy into `dist/`

---

## Development Conventions

### Naming

- **Skill folder names:** kebab-case (e.g., `seo-optimizer`, `docker-containerization`)
- **npm package names:** `@ai-labs-claude-skills/{skill-name}` (scoped)
- **Bash scripts:** kebab-case (e.g., `docker-build.sh`, `docker-run.sh`)
- **Python scripts:** snake_case (e.g., `seo_analyzer.py`, `analyze_finances.py`)
- **`index.js` function names:** skill folder name with hyphens/dots replaced by underscores (handled automatically by `generate-index-files.js`)

### Adding a New Skill

1. Create `packages/skills/<skill-name>/`
2. Write `SKILL.md` with YAML frontmatter (`name` and `description` required)
3. Add scripts to `scripts/`, assets to `assets/`, references to `references/`
4. Run `npm run gen:pkg && npm run gen:index` to auto-generate boilerplate
5. Run `npm run build` to include in `dist/`
6. Submit a PR with a clear description of what the skill does and when it should trigger

### Modifying an Existing Skill

- Primary edits go into `SKILL.md` — this is what Claude reads at runtime
- Scripts in `scripts/` should be self-contained and runnable from the skill's directory
- `dist/` is generated — never edit files there directly; always edit under `packages/skills/` and rebuild
- Do not manually edit auto-generated `index.js` files unless adding real implementation logic

### Code Style

- JavaScript files use ES Module syntax (`import`/`export`, no `require`)
- No TypeScript, no bundler, no linter configured — keep scripts simple and readable
- Python scripts should work with standard library where possible
- Shell scripts should include usage comments at the top

---

## How Skills Are Consumed

When an end user installs this package:

```bash
npm i ai-labs-claude-skills
```

The postinstall hook copies all skills into the user's project at:

```
<their-project>/.claude/skills/<skill-name>/
```

Claude Code then reads `SKILL.md` files from `.claude/skills/` to discover available skills and their trigger conditions.

---

## What Is NOT in This Repo

- No TypeScript compilation step
- No test framework (test script exists but no tests are written)
- No linter or formatter configuration
- No GitHub Actions CI/CD workflows
- No Dockerfile or deployment config for the repo itself

---

## Git Workflow

- Default branch: `main`
- Commit signing: enabled via SSH key (`commit.gpgsign=true`)
- Branch naming for AI-assisted work: `claude/<description>-<id>`
- Always develop on the designated feature branch and push with `git push -u origin <branch>`
- Do not push directly to `main` without a PR

---

## Common Pitfalls

- **Never edit `dist/` directly.** It is overwritten by `npm run build`.
- **`install-skills.mjs` deletes itself** from `node_modules` after installation — this is intentional, not a bug.
- **`SKILL.md` YAML frontmatter is required.** A skill without it won't be properly recognized by Claude.
- **The `index.js` stub is not where skill logic lives.** Actual behavior is defined in `SKILL.md` and `scripts/`.
- **npm workspaces include all `packages/skills/*` directories** — every subfolder becomes its own workspace, so each must have a valid `package.json`.
