---
name: FieldOps
description: Crisp operational UI system for dispatchers and field-service managers built over shadcn/ui.
colors:
  surface-base: '#F8FAFC'
  surface-card: '#FFFFFF'
  ink-primary: '#0F172A'
  ink-muted: '#475569'
  border-subtle: '#E2E8F0'
  accent-primary: '#D97706'
  accent-hover: '#B45309'
  danger: '#DC2626'
typography:
  heading:
    fontFamily: 'Plus Jakarta Sans, system-ui, sans-serif'
    fontWeight: '600'
  body:
    fontFamily: 'Inter, system-ui, sans-serif'
    fontSize: '14px'
    lineHeight: '1.5'
  mono:
    fontFamily: 'JetBrains Mono, monospace'
    fontSize: '13px'
rounded:
  sm: '4px'
  md: '6px'
  lg: '8px'
spacing:
  '2': '8px'
  '4': '16px'
  '6': '24px'
components:
  button-primary:
    background: '{colors.accent-primary}'
    color: '#FFFFFF'
    radius: '{rounded.md}'
  dispatch-card:
    background: '{colors.surface-card}'
    border: '{colors.border-subtle}'
    radius: '{rounded.lg}'
    padding: '{spacing.4}'
---

# FieldOps — Design System

## Brand & Style
High-clarity operational workbench over shadcn/ui defaults, tuned for rapid daytime scanning in noisy dispatch offices.

## Colors
Uses `{colors.surface-base}` canvas with `{colors.surface-card}` elevated panels, `{colors.ink-primary}` text, `{colors.accent-primary}` reserved strictly for primary dispatch actions, and `{colors.danger}` for SLA breaches or errors.

## Typography
Uses `{typography.heading.fontFamily}` for section and card titles, `{typography.body.fontFamily}` for dense schedule tables, and `{typography.mono.fontFamily}` for job IDs and time windows.

## Components
Inherits shadcn/ui `Button`, `Badge`, `Select`, and `Popover` primitives, overriding only `{components.button-primary}` and `{components.dispatch-card}`.
