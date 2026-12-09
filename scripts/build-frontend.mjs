import { mkdir, rm, writeFile } from "node:fs/promises";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { brotliCompress, constants, gzip } from "node:zlib";
import { build } from "esbuild";

const project = fileURLToPath(new URL("../", import.meta.url));
const outdir = join(project, "articles/static/articles/assets");
const { outputFiles } = await build({
  absWorkingDir: project,
  entryPoints: {
    site: "articles/frontend/site.js",
    editor: "articles/frontend/editor.js",
    diagrams: "articles/frontend/diagrams.js",
  },
  outdir,
  bundle: true,
  splitting: true,
  format: "esm",
  minify: true,
  legalComments: "linked",
  loader: { ".woff": "file", ".woff2": "file", ".ttf": "file" },
  write: false,
});

const compressBrotli = promisify(brotliCompress);
const compressGzip = promisify(gzip);
const variants = await Promise.all(outputFiles
  .filter(({ path }) => /\.(css|js)$/.test(path))
  .map(async ({ path, contents }) => {
    const [br, gz] = await Promise.all([
      compressBrotli(contents, {
        params: {
          [constants.BROTLI_PARAM_QUALITY]: constants.BROTLI_MAX_QUALITY,
          [constants.BROTLI_PARAM_MODE]: constants.BROTLI_MODE_TEXT,
        },
      }),
      compressGzip(contents, { level: constants.Z_BEST_COMPRESSION }),
    ]);
    return { path, contents, br, gz };
  }));

// Replace only generated assets, after bundling and compression succeed.
await rm(outdir, { recursive: true, force: true });
await mkdir(outdir, { recursive: true });
const writes = outputFiles.map(({ path, contents }) => writeFile(path, contents));
for (const { path, contents, br, gz } of variants) {
  if (br.length < contents.length) writes.push(writeFile(path + ".br", br));
  if (gz.length < contents.length) writes.push(writeFile(path + ".gz", gz));
}
await Promise.all(writes);

const entries = new Set(["site.js", "site.css", "editor.js", "editor.css", "diagrams.js"]);
const kib = (bytes) => (bytes / 1024).toFixed(1) + " KiB";
for (const { path, contents, br, gz } of variants) {
  const name = basename(path);
  if (entries.has(name)) {
    console.log(`${name}  minified ${kib(contents.length)}  Brotli ${kib(br.length)}  gzip ${kib(gz.length)}`);
  }
}
