## Purpose

Defines how resource cards present content and selection in the catalog grid.

## ADDED Requirements

### Requirement: Content-first card

A resource card SHALL use a 3:4 cover, a one-line title, and a muted metadata line. It MUST NOT use a drop shadow in the resting state.

#### Scenario: Resting card

- **WHEN** a card is not hovered or selected
- **THEN** it shows a 1px border and no shadow

### Requirement: Visible selection and focus

A selected card SHALL show a primary-soft surface and a 2px primary inset on the left edge. A keyboard-focused card SHALL show a visible focus ring.

#### Scenario: Select a card

- **WHEN** the user clicks or presses Enter on a card
- **THEN** the card shows the selected treatment and the info pane updates
