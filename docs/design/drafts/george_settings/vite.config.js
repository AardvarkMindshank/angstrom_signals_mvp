import path from "path"; import { createRequire } from "module";
const web = path.resolve(__dirname, "../../../../web"), need = createRequire(web + "/package.json"), react = need("@vitejs/plugin-react");
export default { root: __dirname, base: "./", publicDir: false, plugins: [(react.default || react)()], resolve: { alias: { react: web + "/node_modules/react", "react-dom": web + "/node_modules/react-dom", "@web": web + "/src" } }, server: { fs: { strict: false } },
  build: { outDir: "/home/claude/gkset", emptyOutDir: true, assetsInlineLimit: 1e8, cssCodeSplit: false, modulePreload: false, rollupOptions: { output: { inlineDynamicImports: true } } } };
