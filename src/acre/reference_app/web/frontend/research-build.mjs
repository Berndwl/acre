import { build } from 'esbuild';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { compile } from '@tailwindcss/node';
import { Scanner } from '@tailwindcss/oxide';

await mkdir('../assets', { recursive: true });
const compiler = await compile(await readFile('research/style.css', 'utf8'), { base: process.cwd(), onDependency() {} });
const scanner = new Scanner({ sources: compiler.sources });
await writeFile('../assets/research.css', compiler.build(scanner.scan()));
await build({
  entryPoints: ['research/app.tsx'],
  bundle: true,
  minify: true,
  outfile: '../assets/research.js',
  format: 'iife',
  target: ['es2020'],
  jsx: 'automatic',
  legalComments: 'eof',
  define: { 'process.env.NODE_ENV': '"production"' }
});
console.log('Successfully built research.js and research.css into ../assets/');
