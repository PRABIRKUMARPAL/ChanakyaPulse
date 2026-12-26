#!/usr/bin/env node
/**
 * fix-links.js
 *
 * Usage:
 *   node fix-links.js --dir ./path/to/project [--apply] [--verbose] [--exts ".html,.css,.js,.ts"]
 *
 * Default: dry-run (no files written). Use --apply to write changes (makes backups).
 *
 * NOTE: Install dependencies listed below before running.
 */

const fs = require('fs');
const path = require('path');
const fg = require('fast-glob');
const cheerio = require('cheerio');
const postcss = require('postcss');
const valueParser = require('postcss-value-parser');
const { parse } = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');
const { argv } = require('process');

function arg(name, defaultValue = undefined) {
  const i = argv.indexOf(name);
  if (i === -1) return defaultValue;
  const v = argv[i+1];
  if (!v || v.startsWith('--')) return true;
  return v;
}

const projectDir = path.resolve(arg('--dir', '.'));
const apply = !!arg('--apply', false);
const verbose = !!arg('--verbose', false);
const exts = (arg('--exts', '.html,.css,.js,.ts')).split(',').map(e => e.trim());
const backupDir = path.join(projectDir, '.fixlinks_backup_' + Date.now());

if (!fs.existsSync(projectDir) || !fs.lstatSync(projectDir).isDirectory()) {
  console.error('Invalid project dir:', projectDir);
  process.exit(1);
}

console.log(`Project root: ${projectDir}`);
console.log(`Mode: ${apply ? 'APPLY (will write files, backups in ' + backupDir + ')' : 'DRY-RUN (no files changed)'}`);
console.log('Scanning for files...');

(async function main(){
  // 1) index all files
  const patterns = exts.map(e => `**/*${e}`);
  const entries = await fg(patterns, {cwd: projectDir, dot: true, onlyFiles: true, followSymbolicLinks: true});
  const absoluteFiles = entries.map(f => path.join(projectDir, f));
  const fileSet = new Set(absoluteFiles.map(p => path.resolve(p)));

  function existsCandidate(candidate) {
    if (!candidate) return false;
    // Try candidate as-is, and with common extensions
    const cAbs = path.resolve(candidate);
    if (fileSet.has(cAbs) || fs.existsSync(cAbs)) return cAbs;
    const tryExts = ['', '.html', '.htm', '.js', '.ts', '.css', '.json', '.svg', '.png', '.jpg', '.jpeg', '.gif'];
    for (const ex of tryExts) {
      const attempt = cAbs + ex;
      if (fileSet.has(attempt) || fs.existsSync(attempt)) return attempt;
    }
    // try index.html inside directory
    if (fs.existsSync(cAbs) && fs.lstatSync(cAbs).isDirectory()) {
      const idx = path.join(cAbs, 'index.html');
      if (fileSet.has(idx) || fs.existsSync(idx)) return idx;
    }
    return false;
  }

  function computeRel(fromFile, targetAbs) {
    const fromDir = path.dirname(fromFile);
    let rel = path.relative(fromDir, targetAbs).split(path.sep).join('/');
    if (!rel) rel = './' + path.basename(targetAbs);
    // If target is index.html and rel ends with 'index.html', you may prefer './' + dirname
    return rel;
  }

  const changes = []; // {file, original, fixed}

  // HTML handler
  function processHTML(filePath, content) {
    const $ = cheerio.load(content, {decodeEntities: false});
    const selectorAttrs = [
      ['a', 'href'],
      ['link', 'href'],
      ['script', 'src'],
      ['img', 'src'],
      ['iframe', 'src'],
      ['source', 'src'],
      ['video', 'src'],
      ['audio', 'src'],
      ['use', 'href'], // svg <use xlink:href> sometimes
    ];
    for (const [sel, attr] of selectorAttrs) {
      $(sel).each((i, el) => {
        const orig = $(el).attr(attr);
        if (!orig || orig.startsWith('http://') || orig.startsWith('https://') || orig.startsWith('data:') || orig.startsWith('//') || orig.startsWith('#')) return;
        // Resolve orig relative to file
        const resolved = path.resolve(path.dirname(filePath), orig);
        const found = existsCandidate(resolved) || existsCandidate(path.resolve(projectDir, orig.replace(/^\/+/, '')));
        if (found) {
          const newRel = computeRel(filePath, found);
          if (newRel !== orig) {
            changes.push({file: filePath, original: orig, fixed: newRel});
            $(el).attr(attr, newRel);
          }
        } else {
          if (verbose) console.log(`[HTML] Not found target for ${orig} in ${filePath}`);
        }
      });
    }
    return $.html();
  }

  // CSS handler
  async function processCSS(filePath, content) {
    const root = postcss.parse(content, {from: filePath});
    root.walkDecls(decl => {
      if (!decl.value || decl.value.indexOf('url(') === -1) return;
      const parsed = valueParser(decl.value);
      parsed.walk(node => {
        if (node.type === 'function' && node.value === 'url' && node.nodes.length) {
          let urlNode = node.nodes[0];
          const orig = urlNode.value.trim().replace(/(^['"]|['"]$)/g, '');
          if (!orig || orig.startsWith('http') || orig.startsWith('data:') || orig.startsWith('//')) return;
          const resolved = path.resolve(path.dirname(filePath), orig);
          const found = existsCandidate(resolved) || existsCandidate(path.resolve(projectDir, orig.replace(/^\/+/, '')));
          if (found) {
            const newRel = computeRel(filePath, found);
            if (newRel !== orig) {
              changes.push({file: filePath, original: orig, fixed: newRel});
              urlNode.value = newRel;
            }
          } else {
            if (verbose) console.log(`[CSS] Not found target for ${orig} in ${filePath}`);
          }
        }
      });
      decl.value = parsed.toString();
    });
    return root.toString();
  }

  // JS/TS handler (imports + require + dynamic import)
  function processJS(filePath, content) {
    let ast;
    try {
      ast = parse(content, {sourceType: 'unambiguous', plugins: ['typescript', 'jsx', 'dynamicImport']});
    } catch (e) {
      if (verbose) console.warn(`[JS] parse failed for ${filePath}: ${e.message}`);
      return null; // skip
    }
    let changed = false;
    traverse(ast, {
      enter(pathNode) {
        // static import/export
        if ((pathNode.isImportDeclaration() || pathNode.isExportAllDeclaration() || pathNode.isExportNamedDeclaration()) && pathNode.node.source && pathNode.node.source.value && typeof pathNode.node.source.value === 'string') {
          const orig = pathNode.node.source.value;
          if (orig.startsWith('http') || orig.startsWith('/') || orig.startsWith('.')) {
            if (orig.startsWith('http')) return;
            const resolved = path.resolve(path.dirname(filePath), orig);
            const found = existsCandidate(resolved) || existsCandidate(path.resolve(projectDir, orig.replace(/^\/+/, '')));
            if (found) {
              const newRel = computeRel(filePath, found);
              if (newRel !== orig) {
                pathNode.node.source.value = newRel;
                changes.push({file: filePath, original: orig, fixed: newRel});
                changed = true;
              }
            } else if (verbose) {
              console.log(`[JS] Not found for ${orig} in ${filePath}`);
            }
          }
        }
        // require(...) and dynamic import
        if (pathNode.isCallExpression()) {
          const callee = pathNode.node.callee;
          if ((t.isIdentifier(callee) && callee.name === 'require') || t.isImport(callee)) {
            const arg = pathNode.node.arguments && pathNode.node.arguments[0];
            if (arg && t.isStringLiteral(arg)) {
              const orig = arg.value;
              if (orig.startsWith('http') || orig.startsWith('//')) return;
              const resolved = path.resolve(path.dirname(filePath), orig);
              const found = existsCandidate(resolved) || existsCandidate(path.resolve(projectDir, orig.replace(/^\/+/, '')));
              if (found) {
                const newRel = computeRel(filePath, found);
                if (newRel !== orig) {
                  arg.value = newRel;
                  changes.push({file: filePath, original: orig, fixed: newRel});
                  changed = true;
                }
              } else if (verbose) {
                console.log(`[JS] Not found for ${orig} in ${filePath}`);
              }
            }
          }
        }
      }
    });
    if (!changed) return null;
    const out = generate(ast, {}, content).code;
    return out;
  }

  // Iterate files
  for (const f of absoluteFiles) {
    const ext = path.extname(f).toLowerCase();
    let content = fs.readFileSync(f, 'utf8');
    let newContent = null;
    try {
      if (ext === '.html' || ext === '.htm') {
        newContent = processHTML(f, content);
      } else if (ext === '.css') {
        newContent = await processCSS(f, content);
      } else if (ext === '.js' || ext === '.ts' || ext === '.jsx' || ext === '.tsx') {
        newContent = processJS(f, content);
      } else {
        // skip other extensions
      }
    } catch (e) {
      console.warn(`Error processing ${f}: ${e.message}`);
      continue;
    }
    if (newContent !== null && newContent !== content) {
      // write or dry-run
      if (apply) {
        // ensure backup
        const relPath = path.relative(projectDir, f);
        const backupPath = path.join(backupDir, relPath);
        fs.mkdirSync(path.dirname(backupPath), {recursive: true});
        fs.copyFileSync(f, backupPath);
        fs.writeFileSync(f, newContent, 'utf8');
        if (verbose) console.log(`Updated: ${relPath} (backup saved)`);
      } else {
        if (verbose) console.log(`[DRY] Would update ${path.relative(projectDir, f)}`);
      }
    }
  }

  // Summarize changes
  if (changes.length === 0) {
    console.log('No changes detected.');
  } else {
    console.log(`Detected ${changes.length} potential fixes:`);
    // print a compact summary grouped by file
    const byFile = changes.reduce((acc, c) => {
      acc[c.file] = acc[c.file] || [];
      acc[c.file].push(c);
      return acc;
    }, {});
    for (const [filePath, arr] of Object.entries(byFile)) {
      console.log(`\nFile: ${path.relative(projectDir, filePath)}`);
      for (const c of arr) {
        console.log(`  - ${c.original}  ->  ${c.fixed}`);
      }
    }
    if (!apply) {
      console.log('\nRun with --apply to write changes (backups created). Example:');
      console.log(`  node fix-links.js --dir "${projectDir}" --apply`);
    } else {
      console.log(`\nApplied changes. Backups are in: ${backupDir}`);
    }
  }

})();
