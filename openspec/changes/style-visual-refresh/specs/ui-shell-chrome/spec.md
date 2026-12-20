## Purpose

Defines the height and layering of the application chrome around the content grid.

## ADDED Requirements

### Requirement: Chrome baselines

The toolbar SHALL be 48px, the filter bar 44px, the navigation 200px (collapsed 64px), and the info panel 300px at desktop widths.

#### Scenario: Desktop layout

- **WHEN** the window is at least 1280px wide
- **THEN** the shell uses the documented toolbar, filter, navigation, and info-panel sizes

### Requirement: Quiet layering

The page background SHALL be the page token; toolbars and info panel SHALL use the surface token with 1px borders. Shadows MUST be reserved for floating layers such as popovers and modals.

#### Scenario: Popover

- **WHEN** a popover opens
- **THEN** it is the only visible layer with a shadow
