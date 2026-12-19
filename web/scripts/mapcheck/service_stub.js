// canvas_map_check: the data service stand-in (the map data the real service would send)
export async function call(path) {
  if (path.startsWith("/lattice/map")) return JSON.parse(JSON.stringify(window.__MAP));
  throw new Error("not in the harness: " + path);
}
