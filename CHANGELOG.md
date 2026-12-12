# CHANGELOG

## Unreleased · 2026-12-13

### Fixed

- Pass channel values to ImageStim as RGB bytes to prevent clipping the dark half of the sinusoid.

- Resolve signed tilt from vertical. Signal report onset by increasing contrast after alignment. Save participant data before presenting the summary.
- Reject mismatched profiles. Preserve block seed, run mode and synthetic status. Remove double scaling and exercise a missing report in sampled simulation.
- Exclude invalid report pairs and leave fractions undefined without complete intervals. Keep legacy sessions separate because the geometry and onset cue changed.

## [0.1.0] - 2026-08-23

### Added

- Added a literature-aligned binocular-rivalry baseline with red-cyan dichoptic gratings.
- Added balanced color-to-orientation mappings, 120-second continuous report windows, mixed-percept reports, and dominance/alternation metrics.
- Added alignment and practice screens, hardware documentation, QA and simulation profiles, triggers, and task-specific responder coverage.
- Added fully traceable reference, parameter, stimulus, and paradigm-logic evidence artifacts.

### Changed

- Extended the shared response runtime to retain ordered multi-response keyboard sequences during fixed windows.

### Fixed

- Ensured Python and Web runtimes preserve the same response identities and timestamps for continuous report.
