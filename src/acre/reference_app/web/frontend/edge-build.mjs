import { build } from 'esbuild';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { compile } from '@tailwindcss/node';
import { Scanner } from '@tailwindcss/oxide';

await mkdir('../assets', { recursive: true });
const compiler = await compile(await readFile('edge/style.css', 'utf8'), { base: process.cwd(), onDependency() {} });
const scanner = new Scanner({ sources: compiler.sources });
await writeFile('../assets/edge.css', compiler.build(scanner.scan()) + '\n' + await readFile('edge/review.css', 'utf8') + '\n' + await readFile('edge/chat-lab.css', 'utf8'));
await build({
  entryPoints: ['edge/app.tsx'], bundle: true, minify: true,
  outfile: '../assets/edge.js', format: 'iife', target: ['es2020'],
  jsx: 'automatic', legalComments: 'eof',
  define: { 'process.env.NODE_ENV': '"production"' },
});
// Preserve dependency license comments, without trailing spaces in generated files.
await writeFile('../assets/edge.js', (await readFile('../assets/edge.js', 'utf8')).replace(/[\t ]+$/gm, ''));
