# React Bits Pro Reference Specs (Public Docs & Copy-for-AI Metadata)

Copied legitimately from public `pro.reactbits.dev` previews, `Props` tables, and `Copy for AI` metadata (no license bypass). Adapted into 100% local-first Vanilla JS + CSS inside OncoCircle AI without external CDNs.

---

## 1. Blur Highlight (`Text > Reveal & Decode`)
- **OncoCircle AI Adaptation:** **Calm Key-Phrase Wash** (`.key-wash` swipe highlight behind temperatures, dosages, Nadir Day windows, and ER call instructions — blur skipped for chemo-brain clarity).
- **Install command:**
  ```bash
  npx shadcn@latest add @reactbits-starter/blur-highlight-tw
  ```
- **Public Markdown:**
  ```markdown
  # Blur Highlight

  A paragraph that blurs in and highlights key phrases

  - Type: React Bits Pro component
  - Category: Text · Reveal & Decode
  - Docs: https://pro.reactbits.dev/docs/components/blur-highlight
  - Registry item: @reactbits-starter/blur-highlight-tw
  ```
- **Public Prompt:**
  `Add the "Blur Highlight" component from React Bits Pro to my project.` (`highlightedBits`, `highlightColor`, `highlightDelay: 0.4s`, `highlightDuration: 1s`, `highlightDirection: "left"`, `blurAmount`, `inactiveOpacity`).

---

## 2. Ghost Type (`Text > Reveal & Decode`)
- **OncoCircle AI Adaptation:** **Tap-to-Fill Prompt Hints** in Care Rooms composer & OncoGuide AI (calm rotating examples with `Tap to use` pill, paused on hover/focus, zero continuous erase/retype loop).
- **Install command:**
  ```bash
  npx shadcn@latest add @reactbits-starter/ghost-type-tw
  ```
- **Docs:** https://pro.reactbits.dev/docs/components/ghost-type
- **Key Props:** `text`, `completions`, `ghostOpacity: 0.38`, `hint: true`, `hintLabel: "Tab"`, `pauseOnHover: true`, `clickToAccept: true`.

---

## 3. Waveform Player (`Interface > Data & Media`)
- **OncoCircle AI Adaptation:** **Scrubbable Voice Waveform Player** in chat voice notes (`.wf-player`, `barWidth: 3px`, `barGap: 2px`, click/drag waveform scrubbing, `1x / 1.25x / 1.5x` speed chip, `exclusive: true`).
- **Install command:**
  ```bash
  npx shadcn@latest add @reactbits-starter/waveform-player-tw
  ```
- **Docs:** https://pro.reactbits.dev/docs/components/waveform-player
- **Key Props:** `src`, `peaks`, `variant: "card" | "inline"`, `barWidth: 3`, `barGap: 2`, `height: 52 | 30`, `rates: [1, 1.25, 1.5]`, `exclusive: true`, `live: true`.

---

## 4. Story Player (`Interface > Data & Media`)
- **OncoCircle AI Adaptation:** **Guided 4-Step Check-In Mode** inside `1-Min Cancer Check-In` (segmented top progress bars, 1 calm question per card, touch-friendly `Back / Next`, zero cognitive overload).
- **Install command:**
  ```bash
  npx shadcn@latest add @reactbits-starter/story-player-tw
  ```
- **Docs:** https://pro.reactbits.dev/docs/components/story-player
- **Key Props:** `slides`, `duration: 5000`, `transition: "blur" | "slide" | "cube"`, `radius: 24`, `onChange`, `ref: { next, prev, goTo }`.

---

## 5. Onboarding 3 (`Application UI > Onboarding > onboarding-3`)
- **OncoCircle AI Adaptation:** **4-Step Care Setup Checklist** at top of `Today & Activity` (`Get set up` header, horizontal progress bar + `X of 4 done`, per-row checkbox + deep-link action pills, persistent dismiss/restore).
- **Install command:**
  ```bash
  npx shadcn@latest add @reactbits-pro/onboarding-3
  ```
- **Docs:** https://pro.reactbits.dev/docs/app-ui/onboarding/onboarding-3
