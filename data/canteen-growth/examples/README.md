# Canteen Growth v0.4 Examples

Eight demo customers are embedded in `src/canteen-growth/v04-data.ts` and covered by tests:

- `government`
- `stateOwnedGroup`
- `manufacturingPark`
- `countySchools`
- `university`
- `hospital`
- `groupCaterer`
- `existingSystem`

Use them with:

```bash
node ./bin/canteen-growth.js playbook --example government
node ./bin/canteen-growth.js proposal --example countySchools --external
node ./bin/canteen-growth.js brief --example stateOwnedGroup
```
