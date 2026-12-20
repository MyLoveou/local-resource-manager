## Purpose

Defines the visual language used by the desktop renderer so high-frequency controls share one set of dimensions, colors, and states.

## ADDED Requirements

### Requirement: Semantic visual tokens

The renderer SHALL expose light and dark semantic tokens for page, surface, raised surface, muted surface, text, muted text, border, border-strong, primary, primary-hover, primary-pressed, primary-soft, accent, danger, warning, success, and focus ring.

#### Scenario: Theme switch keeps semantics

- **WHEN** the app switches between light and dark themes
- **THEN** every component resolves the same semantic role to the theme's value

### Requirement: Unified control sizing

Primary controls SHALL use the shared heights (28/32/36), radii (4/6/10), and 13px body size unless a documented exception exists.

#### Scenario: Button and input align

- **WHEN** a button and an input appear on the same form row
- **THEN** both use the same control height and radius
