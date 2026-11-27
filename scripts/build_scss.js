#!/usr/bin/env node
/**
 * scripts/build_scss.js
 * 
 * MELODI ERP - SCSS Compiler & Minifier
 * 
 * Compiles all SCSS (.scss) files in the project directly to CSS (.css)
 * in the EXACT SAME location as their source, minified/compressed, targeting maximum
 * browser compatibility. Partials starting with '_' are skipped as direct targets
 * but imported into main stylesheets.
 * 
 * Usage:
 *   node scripts/build_scss.js          # Compile all .scss files
 *   node scripts/build_scss.js --watch  # Watch and recompile on the fly
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as sass from 'sass';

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

/**
 * Recursively find all .scss files in a directory
 * @param {string} dir
 * @returns {string[]}
 */
function findScssFiles(dir) {
  const results = [];
  try {
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    for (const entry of entries) {
      if (entry.isDirectory()) {
        if (!IGNORED_DIRS.has(entry.name) && !entry.name.startsWith('.')) {
          results.push(...findScssFiles(path.join(dir, entry.name)));
        }
      } else if (entry.isFile()) {
        // Collect .scss files that are NOT partials (partials start with _)
        if (entry.name.endsWith('.scss') && !entry.name.startsWith('_')) {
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
 * Compile a single .scss file to .css in the same directory (compressed)
 * @param {string} scssPath
 * @returns {Promise<boolean>}
 */
async function compileFile(scssPath) {
  const relPath = path.relative(ROOT_DIR, scssPath);
  const cssPath = scssPath.replace(/\.scss$/, '.css');
  const relCssPath = path.relative(ROOT_DIR, cssPath);
  const mapPath = `${cssPath}.map`;

  try {
    const srcStat = fs.statSync(scssPath);
    const result = sass.compile(scssPath, {
      style: 'compressed',
      sourceMap: true,
      loadPaths: [path.dirname(scssPath), ROOT_DIR],
    });

    // Write CSS output
    let cssContent = result.css;
    if (result.sourceMap) {
      const mapFileName = path.basename(mapPath);
      cssContent += `\n/*# sourceMappingURL=${mapFileName} */`;
      fs.writeFileSync(mapPath, JSON.stringify(result.sourceMap));
    }

    fs.writeFileSync(cssPath, cssContent);

    const outStat = fs.statSync(cssPath);
    const reduction = srcStat.size > 0 
      ? Math.round((1 - outStat.size / srcStat.size) * 100) 
      : 0;

    console.log(`✓ [SCSS] ${relPath} ➔ ${relCssPath} (${outStat.size} B, -${reduction}%)`);
    return true;
  } catch (err) {
    console.error(`✗ [SCSS] Erreur lors de la compilation de ${relPath}:`);
    console.error(err.message || err);
    return false;
  }
}

/**
 * Main compilation routine
 */
async function main() {
  const isWatch = process.argv.includes('--watch') || process.argv.includes('-w');

  console.log('🔍 Recherche des fichiers SCSS dans le projet MELODI...');
  const files = [
    ...findScssFiles(path.join(ROOT_DIR, 'base')),
    ...findScssFiles(path.join(ROOT_DIR, 'modules')),
    ...findScssFiles(path.join(ROOT_DIR, 'static')),
  ];

  if (files.length === 0) {
    console.log('ℹ Aucun fichier .scss trouvé à compiler.');
  } else {
    console.log(`📦 Compilation et compression de ${files.length} fichier(s) SCSS...`);
    let successCount = 0;
    for (const file of files) {
      if (await compileFile(file)) {
        successCount++;
      }
    }
    console.log(`✨ Terminé : ${successCount}/${files.length} fichier(s) SCSS compilé(s) avec succès.\n`);
  }

  if (isWatch) {
    console.log('👀 Mode surveillance actif : écoute des modifications SCSS...');
    const watchDirs = [
      path.join(ROOT_DIR, 'base'),
      path.join(ROOT_DIR, 'modules'),
    ];

    for (const wDir of watchDirs) {
      if (!fs.existsSync(wDir)) continue;
      fs.watch(wDir, { recursive: true }, async (eventType, filename) => {
        if (!filename || !filename.endsWith('.scss')) return;
        const fullPath = path.join(wDir, filename);
        if (path.basename(filename).startsWith('_')) {
          // If a partial changed, recompile all non-partial SCSS files
          console.log(`\n🔄 Modification détectée sur le partial ${filename}, recompilation globale...`);
          const allScss = [
            ...findScssFiles(path.join(ROOT_DIR, 'base')),
            ...findScssFiles(path.join(ROOT_DIR, 'modules')),
          ];
          for (const f of allScss) {
            await compileFile(f);
          }
        } else if (fs.existsSync(fullPath)) {
          console.log(`\n🔄 Modification détectée sur ${filename}...`);
          await compileFile(fullPath);
        }
      });
    }
  }
}

main().catch(err => {
  console.error('Fatal SCSS build error:', err);
  process.exit(1);
});
