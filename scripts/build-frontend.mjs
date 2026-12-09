import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { brotliCompress, constants, gzip } from "node:zlib";
import { build } from "esbuild";
import postcss from "postcss";
import tailwind from "@tailwindcss/postcss";
import nesting from "postcss-nesting";

const project = fileURLToPath(new URL("../", import.meta.url));
const outdir = join(project, "articles/static/articles/assets");
const siteStyles = join(project, "frontend/styles/site.pcss");
const entryPoints = {
  theme: "frontend/theme.ts",
  site: "frontend/site.ts",
  article: "frontend/article.ts",
  reader: "frontend/reader.ts",
  upload: "frontend/upload/index.ts",
  editor: "frontend/editor/index.ts",
  "related-note-picker": "frontend/related-note-picker.ts",
};
const { outputFiles } = await build({
  absWorkingDir: project,
  entryPoints,
  outdir,
  plugins: [{
    name: "postcss",
    setup(builder) {
      builder.onLoad({ filter: /\.pcss$/ }, async ({ path }) => {
        const source = await readFile(path, "utf8");
        const { css } = await postcss(path === siteStyles ? [tailwind({ base: project, optimize: false }), nesting()] : [nesting()]).process(source, { from: path });
        return { contents: css, loader: "css", resolveDir: dirname(path) };
      });
    },
  }],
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
// Cloud-synced directories (for example OneDrive placeholders) can reject
// removing the directory itself. In that case keep the folder and overwrite
// the emitted assets below; unused content-hashed chunks are harmless.
try {
  await rm(outdir, { recursive: true, force: true });
} catch (error) {
  if (!new Set(["EPERM", "EBUSY", "EACCES"]).has(error?.code)) throw error;
  console.warn("Could not replace the generated assets folder; updating files in place.");
}
await mkdir(outdir, { recursive: true });
const writes = outputFiles.map(({ path, contents }) => writeFile(path, contents));
for (const { path, contents, br, gz } of variants) {
  if (br.length < contents.length) writes.push(writeFile(path + ".br", br));
  if (gz.length < contents.length) writes.push(writeFile(path + ".gz", gz));
}
await Promise.all(writes);

const kib = (bytes) => (bytes / 1024).toFixed(1) + " KiB";
for (const { path, contents, br, gz } of variants) {
  const name = basename(path);
  if (Object.hasOwn(entryPoints, name.split(".")[0])) {
    console.log(`${name}  minified ${kib(contents.length)}  Brotli ${kib(br.length)}  gzip ${kib(gz.length)}`);
  }
}
