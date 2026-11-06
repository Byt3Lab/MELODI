#!/usr/bin/env node
/**
 * scripts/build_ts.js
 * 
 * MELODI ERP - TypeScript Compiler & Minifier
 * 
 * Compiles all TypeScript (.ts) files in the project directly to JavaScript (.js)
 * in the EXACT SAME location as their source, minified/compressed, targeting maximum
 * browser compatibility.
 * 
 * Usage:
 *   node scripts/build_ts.js          # Compile all .ts files
 *   node scripts/build_ts.js --watch  # Watch and recompile on the fly
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import esbuild from 'esbuild';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');

// Directories to ignore during discovery
const IGNORED_DIRS = new Set([
  'node_modules',
  'venv',
  '.venv',
  'env',
  'storage',
  'test_storage',
  '.git',
  '.vscode',
  '.idea',
  'dist',
  'build',
]);

// Browser targets for maximum compatibility
const TARGETS = ['es2017', 'chrome61', 'firefox60', 'safari11', 'edge16'];

/**
 * Recursively find all .ts files in a directory
 * @param {string} dir
 * @returns {string[]}
 */
function findTsFiles(dir) {
  const results = [];
  try {
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    for (const entry of entries) {
      if (entry.isDirectory()) {
        if (!IGNORED_DIRS.has(entry.name) && !entry.name.startsWith('.')) {
          results.push(...findTsFiles(path.join(dir, entry.name)));
        }
      } else if (entry.isFile()) {
        if (entry.name.endsWith('.ts') && !entry.name.endsWith('.d.ts')) {
          results.push(path.join(dir, entry.name));
        }
      }
    }
  } catch (err) {
    // Ignore unreadable directories
  }
  return results;
}

/**
 * Compile a single .ts file to .js in the same directory (compressed)
 * @param {string} tsPath
 * @returns {Promise<boolean>}
 */
async function compileFile(tsPath) {
  const relPath = path.relative(ROOT_DIR, tsPath);
  const jsPath = tsPath.replace(/\.ts$/, '.js');
  const relJsPath = path.relative(ROOT_DIR, jsPath);

  try {
    const srcStat = fs.statSync(tsPath);
    const result = await esbuild.build({
      entryPoints: [tsPath],
      outfile: jsPath,
      bundle: false,
      format: 'esm',
      target: TARGETS,
      minify: true,
      sourcemap: true,
      legalComments: 'none',
      logLevel: 'silent',
    });

    const outStat = fs.statSync(jsPath);
    const reduction = srcStat.size > 0 
      ? Math.round((1 - outStat.size / srcStat.size) * 100) 
      : 0;

    console.log(`✓ [TS] ${relPath} ➔ ${relJsPath} (${outStat.size} B, -${reduction}%)`);
    return true;
  } catch (err) {
    console.error(`✗ [TS Error] ${relPath}:`, err.message || err);
    return false;
  }
}

/**
 * Main execution
 */
async function main() {
  const isWatch = process.argv.includes('--watch') || process.argv.includes('-w');

  console.log('🔍 Recherche des fichiers TypeScript dans le projet MELODI...');
  const files = findTsFiles(ROOT_DIR);

  if (files.length === 0) {
    console.log('ℹ Aucun fichier .ts trouvé pour le moment.');
    console.log('  Placez des fichiers .ts dans base/static/ ou modules/<module>/static/ pour compilation automatique.');
  } else {
    console.log(`📦 Compilation et compression de ${files.length} fichier(s) TypeScript...`);
    let successCount = 0;
    for (const f of files) {
      const ok = await compileFile(f);
      if (ok) successCount++;
    }
    console.log(`✨ Terminé : ${successCount}/${files.length} fichier(s) compilé(s) avec succès.`);
  }

  if (isWatch) {
    console.log('\n👀 Mode veille (--watch) actif. Surveillance des modifications TypeScript...');
    const watchedDirs = [
      path.join(ROOT_DIR, 'base', 'static'),
      path.join(ROOT_DIR, 'modules'),
      path.join(ROOT_DIR, 'static'),
    ].filter(d => fs.existsSync(d));

    for (const dir of watchedDirs) {
      fs.watch(dir, { recursive: true }, async (eventType, filename) => {
        if (!filename) return;
        if (filename.endsWith('.ts') && !filename.endsWith('.d.ts')) {
          const fullPath = path.join(dir, filename);
          if (fs.existsSync(fullPath)) {
            console.log(`\n🔄 Modification détectée: ${filename}`);
            await compileFile(fullPath);
          }
        }
      });
    }

    // Keep process alive
    process.stdin.resume();
  }
}

main().catch(err => {
  console.error('Erreur fatale:', err);
  process.exit(1);
});
