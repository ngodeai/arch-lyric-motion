<div align="center">

<img src="arch-lyric-motion/assets/ngodeai-wordmark.png" alt="NgodeAI" height="56">

# NgodeAI Skills

**Skill collection for AI coding agents — self-contained, locally runnable, no hosted dependencies.**

Each skill lives in its own top-level folder with a `SKILL.md` contract, scripts, references, and a README.

</div>

---

## Skills

| Skill | What it does | Highlights |
|---|---|---|
| **[arch-lyric-motion](arch-lyric-motion/)** | Portrait 3D kinetic-typography lyric videos from your own audio + exact lyrics | Arch Linux/Hyprland curved OLED desktop, per-glyph phonetic typing, caret-following 120 Hz camera, local CTC alignment, QA-gated MP4 export<br>[README](arch-lyric-motion/README.md) · [SKILL.md](arch-lyric-motion/SKILL.md) |

---

## Repo layout

```
.
├── .gitignore
├── README.md                  # this index
└── <skill-name>/              # one folder per skill
    ├── SKILL.md               # agent contract (name, description, workflow)
    ├── README.md              # human docs: demo, install, usage
    ├── assets/                # bundled fonts, licenses, presets, brand art
    ├── references/            # deep docs loaded on demand
    ├── scripts/               # implementation + CLI entry points
    ├── examples/              # fixtures and self-checks
    └── demo/                  # sample output + preview GIFs
```

## Adding a new skill

1. Create `<skill-name>/` at repo root — one folder per skill, nothing shared across folders.
2. Add `SKILL.md` with YAML frontmatter:
   ```yaml
   ---
   name: <skill-name>
   description: When to use it, and when not to.
   ---
   ```
3. Add `README.md` with demo, requirements, quick start, layout.
4. Keep everything relative to the skill folder; no absolute machine paths, no credentials, no bundled model weights or copyrighted media.
5. Add a row to the **Skills** table above.
6. Verify the skill's own smoke check or example before committing.

## Conventions

- Skill folder name == `SKILL.md` `name` == README title.
- Skills are portable: install into any agent by copying the folder.
- Bundled third-party assets keep their license file beside them.
- No network calls at runtime; bring your own models/inputs.
