// canvas_map_check: bundles the harness, with the data service swapped for service_stub.js
import { build } from "esbuild";
import path from "path";
import { fileURLToPath } from "url";
const here = path.dirname(fileURLToPath(import.meta.url));
await build({
  entryPoints: [path.join(here, "entry.jsx")], bundle: true, outdir: process.argv[2], jsx: "automatic",
  loader: { ".js": "jsx" }, logLevel: "warning",
  define: { "import.meta.env.BASE_URL": '"/"', "import.meta.env.VITE_DATA_URL": '""' },
  plugins: [{ name: "stub", setup(b) { b.onResolve({ filter: /lib\/service\.js$/ }, () => ({ path: path.join(here, "service_stub.js") })); } }],
});
