# Contributing to North Star Framework

Thank you for your interest in contributing to the North Star Framework! This document provides guidelines for contributing to this project.

---

## 🌟 Our Philosophy

> "Build with intention. Ship with confidence."

We welcome contributions that align with our core principles:
- **Load Balancing vs Token Burning** — Efficiency matters
- **Confidence Calibration vs Runaway Execution** — Quality over speed
- **Methodology-First vs Tool-First** — Process defines tools, not vice versa

---

## 📋 Table of Contents

- [Code of Conduct](#code-of-conduct)
- [How Can I Contribute?](#how-can-i-contribute)
- [Reporting Issues](#reporting-issues)
- [Suggesting Enhancements](#suggesting-enhancements)
- [Pull Request Process](#pull-request-process)
- [Style Guidelines](#style-guidelines)
- [Community](#community)

---

## Code of Conduct

This project adheres to a code of conduct that all contributors are expected to follow:

- **Be Respectful** — Treat everyone with respect and consideration
- **Be Constructive** — Provide helpful feedback and suggestions
- **Be Collaborative** — Work together toward shared goals
- **Be Patient** — Remember that maintainers are volunteers

---

## How Can I Contribute?

### 🐛 Reporting Issues

Found a bug or inconsistency? Please help us improve!

1. **Search existing issues** to avoid duplicates
2. **Use the issue template** when available
3. **Provide context:**
   - Which component? (Blueprint, MBF, Bootstrap, BRIDGE)
   - What did you expect?
   - What actually happened?
   - Steps to reproduce

### 💡 Suggesting Enhancements

Have an idea to make the framework better?

1. **Check existing issues/discussions** for similar suggestions
2. **Describe the problem** your enhancement solves
3. **Explain your proposed solution**
4. **Consider the scope** — Does this fit the framework's philosophy?

### 📝 Documentation Improvements

Documentation is crucial for adoption. You can help by:

- Fixing typos or unclear explanations
- Adding examples or use cases
- Improving section organization
- Translating documentation

### 🔧 Code Contributions

Ready to contribute code or content?

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Make your changes
4. Test thoroughly
5. Submit a pull request

---

## Pull Request Process

### Before Submitting

- [ ] Read the relevant documentation (BRIDGE.md for routing)
- [ ] Ensure your changes align with framework philosophy
- [ ] Test your changes in a real project if possible
- [ ] Update documentation if needed

### PR Requirements

1. **Clear title** describing the change
2. **Description** explaining:
   - What changed
   - Why it changed
   - Which components are affected
3. **Reference any related issues** (e.g., "Fixes #123")

### Review Process

1. Maintainer will review within 1-2 weeks
2. Feedback may be provided for revisions
3. Once approved, changes will be merged
4. Your contribution will be acknowledged

---

## Style Guidelines

### Documentation Style

- Use clear, concise language
- Follow existing formatting patterns
- Include examples where helpful
- Use proper Markdown formatting

### Framework Components

| Component | Style Notes |
|-----------|-------------|
| Blueprint v6.5 | Methodology-focused, platform-agnostic, section-numbered |
| MBF v2.5 | Tool-specific, exhaustive options, quality gates per category |
| Bootstrap v1.5 | Action-oriented, beginner-friendly, self-cleaning philosophy |
| BRIDGE v1.5 | Navigation-focused, routing clarity, decision trees |
| GLOBAL_IDE_RULES v1.1 | Universal principles, IDE-specific configs |
| Skills | Description-first, trigger-accurate, specialized knowledge |

### Commit Messages

```
type(scope): brief description

- Detail 1
- Detail 2

Refs: #issue-number
```

Types: `feat`, `fix`, `docs`, `refactor`, `test`

---

## Component-Specific Guidelines

### North Star Blueprint

The Blueprint contains methodology and orchestration patterns. When contributing:

- Maintain platform-agnostic language
- Preserve existing section numbering (or coordinate renumbering)
- Follow the Documentation Hierarchy (Layer 1-5)
- Include quality gates where appropriate

### Master Build Framework v2.5

The MBF contains technology options by category. When contributing:

- Add tools to appropriate categories (1-63+)
- Include for each tool: name, type/provider, best use case, links
- Add cross-category dependencies where relevant
- Match the existing category format (scope, tech stack table, quality gates)
- Include quality gates relevant to the category
- For new categories: use the existing category template structure

**New Category Criteria:**
A new MBF category is warranted when:
- A technology domain requires 3+ distinct tools for comparison
- The domain has distinct quality gates from existing categories
- It represents a meaningfully different architectural decision space

**Currently accepting additions for:**
- Category 57-63 (new in v2.1 — still being refined)
- Any category with tools launched after January 2025

### Bootstrap

Bootstrap is the entry point. When contributing:

- Keep it beginner-friendly
- Maintain self-cleaning philosophy
- Test with fresh projects
- Preserve load-balancing behavior

### BRIDGE

Edit the root `BRIDGE.md` first. After reviewing any changes in the development copy,
keep the navigation text identical in both locations. Leave archived originals alone.

```sh
cp BRIDGE.md "projects/Segment Mods/BRIDGE.md"
python3 scripts/check_cross_refs.py
python3 scripts/test_feature_routes.py
```

When contributing:

- Ensure routes map to correct sections/categories
- Test routing with real queries
- Maintain the navigation hierarchy

### Contributing New Skills

Skills are the fastest-growing part of the NS ecosystem.

**Skill Requirements:**
- Must have a SKILL.md with name, description, and trigger keywords
- Description must use "Use when..." format with 5+ specific trigger phrases
- Include concrete examples of when the skill should and should not fire
- Skill should encode genuinely specialized knowledge (not just restate docs)

**Skill Submission:**
- Place in: `.claude/skills/[skill-name]/SKILL.md`
- Test auto-discovery: does Claude load it without being explicitly asked?
- Test trigger accuracy: does it fire on intended scenarios, not others?
- PR title format: `skill: add [skill-name] skill`

**Good candidate skills:**
- Domain-specific patterns (e.g., specific framework best practices)
- Workflow automation (e.g., deployment checklist for a specific platform)
- Company/org-specific knowledge (your fork)
- Language-specific patterns (e.g., Rust error handling patterns)

### Enhancement ID Format

When suggesting improvements that align with the v6.1 enhancement system:

**Format:** `ENH-NNN — [Component] — [Topic] — [Priority]`

**Example:** `ENH-042 — MBF v2.5 — New Category 64: WebAssembly Runtimes — 🟡 High`

This helps maintainers evaluate and queue enhancements systematically.
Include an Enhancement ID proposal in your issue or PR description.

---

## Community

### Getting Help

- **Issues** — For bugs and feature requests
- **Discussions** — For questions and ideas
- **Twitter** — [@NavigatingTruth](https://twitter.com/NavigatingTruth)

### Recognition

Contributors are recognized in:
- Release notes
- Contributors section (coming soon)
- Community highlights

---

## License

By contributing, you agree that your contributions will be licensed under the same [CC BY-NC-SA 4.0 License](LICENSE) that covers the project.

For commercial licensing inquiries, please contact the repository owner.

---

**Thank you for helping make North Star Framework better!**

*"Build with intention. Ship with confidence."*
