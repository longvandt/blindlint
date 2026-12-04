'use strict';
// End-to-end test in a real VS Code: `npm run test:e2e` (downloads VS Code; needs a display, e.g. xvfb-run on Linux).
const fs = require('fs');
const os = require('os');
const path = require('path');
const { runTests } = require('@vscode/test-electron');

async function main() {
  const workspace = fs.mkdtempSync(path.join(os.tmpdir(), 'pf-e2e-'));
  fs.mkdirSync(path.join(workspace, 'sec'));
  fs.writeFileSync(path.join(workspace, 'main.tex'), '\\documentclass{article}\n\\begin{document}\n\\input{sec/intro}\n\\end{document}\n');
  fs.writeFileSync(path.join(workspace, 'sec', 'intro.tex'), 'Intro.\n\nWrite to jane@uni.edu.\n');
  await runTests({
    extensionDevelopmentPath: path.resolve(__dirname, '../..'),
    extensionTestsPath: path.resolve(__dirname, 'suite.js'),
    launchArgs: [workspace, '--disable-extensions', '--disable-workspace-trust'],
  });
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
