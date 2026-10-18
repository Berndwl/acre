import { build } from 'esbuild';
import { mkdir, writeFile, copyFile } from 'node:fs/promises';
import { readFile } from 'node:fs/promises';
import { integrate } from './integrations.mjs';
import { compile } from '@tailwindcss/node';
import { Scanner } from '@tailwindcss/oxide';
await mkdir('../assets', { recursive: true });
const compiler = await compile(await readFile('utility-input.css', 'utf8'), {base:process.cwd(), onDependency() {}});
const scanner = new Scanner({sources:compiler.sources});
await writeFile('utilities.css', compiler.build(scanner.scan()));
for (const [weight, name] of [[400,'Regular'],[500,'Medium'],[600,'Semibold']]) {
  await copyFile(`node_modules/@fontsource/inter/files/inter-latin-${weight}-normal.woff2`, `../assets/Inter-${name}.woff2`);
}
await copyFile('node_modules/@fontsource/inter/LICENSE', '../assets/Inter-LICENSE.txt');
await build({
  entryPoints: ['index.tsx'], bundle: true, minify: true,
  outfile: '../assets/components.js', format: 'iife', target: ['es2020'],
  external: ['/api/genui/assets/*'],
  jsx: 'automatic', legalComments: 'eof',
  define: { 'process.env.NODE_ENV': '"production"' },
  plugins: [{ name: 'bencho-acre-data', setup(build) {
    build.onLoad({ filter: /[\\/]bencho[\\/].*\.tsx$/ }, async ({path}) => ({
      contents: integrate(await readFile(path, 'utf8'), path.split(/[\\/]/).at(-2)),
      loader: 'tsx',
    }));
  }}],
});
await build({entryPoints:['mermaid.ts'], bundle:true, minify:true, outfile:'../assets/mermaid.js', format:'iife', target:['es2020'], legalComments:'eof'});
