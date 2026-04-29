# Test Plan: Canteen Growth Agency

## Scope

This test plan covers the Canteen Growth Agency MVP:

- Recommendation engine score bounds and required output sections.
- Six built-in demo scenarios.
- CLI JSON output for one representative scenario.

## Commands

```bash
npm test
node ./bin/canteen-growth.js --list-scenarios
node ./bin/canteen-growth.js --scenario county-schools
node ./bin/canteen-growth.js --scenario manufacturing-park --json
```

## Acceptance Notes

- ROI fields must remain assumption-based and include "待业务确认" when customer evidence is missing.
- No test depends on external services or network access.
- The CLI requires Node.js 24 or newer because it executes local TypeScript files directly through Node's built-in type stripping.
