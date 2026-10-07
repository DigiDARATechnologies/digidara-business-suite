import { readdirSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const testRoot = resolve(process.cwd(), process.argv[2] || 'tests');

const collectTests = (directory) => readdirSync(directory, { withFileTypes: true })
  .flatMap((entry) => {
    const path = resolve(directory, entry.name);
    if (entry.isDirectory()) return collectTests(path);
    return entry.isFile() && entry.name.endsWith('.test.js') ? [path] : [];
  });

if (!statSync(testRoot).isDirectory()) {
  console.error(`Test directory does not exist: ${testRoot}`);
  process.exit(1);
}

const testFiles = collectTests(testRoot);
if (!testFiles.length) {
  console.error(`No test files found in: ${testRoot}`);
  process.exit(1);
}

// Several integration tests temporarily mock shared model services. Run files
// serially so those controlled mocks cannot race each other in one process tree.
const result = spawnSync(process.execPath, ['--test', '--test-concurrency=1', ...testFiles], { stdio: 'inherit' });
process.exit(result.status ?? 1);
