// SPDX-License-Identifier: GPL-3.0-or-later
// Apply a single reviewed security update to the separately downloaded SDK.
// The caller verifies the upstream Git blob before invoking this script.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const path = process.argv[2];
if (!path || process.argv.length !== 3) throw new Error('Usage: node prepare-ai-lock.mjs <package-lock.json>');
const lock = JSON.parse(readFileSync(resolve(path), 'utf8'));
const key = 'node_modules/undici';
const matches = Object.keys(lock.packages || {}).filter(p => p.endsWith('/undici'));
const entry = lock.packages?.[key];
const before = {
  version: '7.29.1',
  resolved: 'https://registry.npmjs.org/undici/-/undici-7.29.1.tgz',
  integrity: 'sha512-RYONW2MeafgYlkVOKYKkA/Ag7BmXqgIWCa8t1m0JcxrQg9pI9lEqRhAOruOBCbAohOa/gkCF+iPi9hrgvTzu6Q=='
};
if (lock.lockfileVersion !== 3 || matches.length !== 1 || matches[0] !== key ||
    !entry || Object.entries(before).some(([k, v]) => entry[k] !== v) ||
    entry.dependencies || entry.optionalDependencies || entry.peerDependencies) {
  throw new Error('Unexpected undici lock entry; review the SDK and security pin before proceeding.');
}
Object.assign(entry, {
  version: '7.30.2',
  resolved: 'https://registry.npmjs.org/undici/-/undici-7.30.2.tgz',
  integrity: 'sha512-mLyPQnHwUxaM/rideoK/+KL8DaAJLRl4aBCfmX444aCSLnIaomqPLtNRe2jdCYcsk5wZzXrDIQC8ZeYNRAYyIA=='
});
writeFileSync(resolve(path), JSON.stringify(lock, null, 2) + '\n');
console.log('Reviewed local lockfile update: undici 7.29.1 -> 7.30.2');
