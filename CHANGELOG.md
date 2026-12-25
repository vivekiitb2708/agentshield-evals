# Changelog

## Unreleased

Published v0.4 results, case IDs and labels are unchanged.

### Fixed

- Saved runs and reviewer worksheets no longer become unavailable when the package version changes. Compatibility now depends on the cases and labels, not the version number. Existing ledgers are upgraded when opened.
- The Guarded policy now requires approval for every action except a read. Previously a granted `ticket.delete` or `ticket.send` was allowed without approval.
- `decide` raises `ValueError` for missing or mistyped event fields. Previously `"approved": "false"` counted as approved, a text value for `grants` could match part of a tool name, and a missing `origin` raised `KeyError`.

### Added

- `--suite actions`: six cases covering approved and unapproved delete, send and refund.
