# QUANTORA design system (Phase 2)

Source of truth: `frontend/app/globals.css` (tokens) and `frontend/tailwind.config.js` (Tailwind names).

## Brand colours
| Name | Hex | Tailwind | Use |
|---|---|---|---|
| Deep Forest | `#183B35` | `forest` | Primary action, wordmark mark (light theme) |
| Soft Mint | `#B9E5D2` | `mint` | Primary action and accents (dark theme), selection |
| Warm Ivory | `#F5F0E6` | `ivory` | Page canvas (light theme), text (dark theme) |

## Semantic tokens (switch with `.dark`)
`bg` canvas - `panel` surfaces - `line` hairlines - `fg` / `fg2` / `mute` text - `brand` / `onbrand` actions -
`up` / `down` price or risk movement - `warn` - `info` - `ai` (model labels, a sage tone).
Use these names in components; do not hard-code hex values. Charts read `chartColors(theme)` in `lib/theme.ts`.

## Contrast (WCAG, computed)
Every text token is >= 4.65:1 on both `bg` and `panel` in both themes (light `mute` 4.88:1 on canvas, `fg` 13.9:1;
dark `mute` 7.08:1, `fg` 16.0:1). `onbrand` on `brand`: 10.8:1 light, 8.9:1 dark. Hairline borders are decorative.

## Typography
- Headings (`h1-h3`, `.font-display`): Manrope, loaded with `next/font/google` in `app/layout.tsx`.
- Body: Inter Variable (already a dependency). Financial figures: JetBrains Mono via the `.fig` class.

## Components
- `components/Logo.tsx` - `Logo` (mark + wordmark, optional descriptor) and `LogoMark`. `app/icon.svg` is the favicon.
- `components/ui/Button.tsx` - `primary` / `secondary` / `ghost`, sizes `sm` / `md` / `lg`; renders a link when `href` is set.
- `.card`: flat panel, 1px line, 12px radius. `tone-*` classes are kept in markup but paint nothing; remove during Phase 5.

## Rules
No gradients, no coloured card bars, no glow. Motion must respect `prefers-reduced-motion` (handled globally).
Forecast copy always says volatility = size of moves, never direction.
