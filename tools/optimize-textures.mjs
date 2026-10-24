// Re-encode the PNG textures inside GLB files as lossless WebP (EXT_texture_webp), in place.
//
//   npm run optimize                      # every figure and scene in public/
//   node tools/optimize-textures.mjs public/models/vader.glb
//
// Every pixel the browser shows stays the same: each new image is decoded and compared with the original before it
// replaces it, and is kept only when it's smaller. 16-bit PNGs come out 8-bit, which is what WebGL gets from them
// anyway. JPEG and WebP textures are left alone. Run it after rebuilding a figure or scene.
import { NodeIO, VertexLayout } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTTextureWebP } from '@gltf-transform/extensions';
import sharp from 'sharp';
import fs from 'node:fs';

const files = process.argv.slice(2);
if (!files.length) {
  console.error('usage: node tools/optimize-textures.mjs file.glb [...]');
  process.exit(1);
}
// keep each vertex attribute in its own buffer as Blender writes them: interleaved morph targets load in three.js as
// InterleavedBufferAttributes, which the figure library can't transform
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).setVertexLayout(VertexLayout.SEPARATE);
const pixels = (data) => sharp(data).ensureAlpha().toColourspace('srgb').raw({ depth: 'uchar' }).toBuffer();
const MB = (n) => (n / 1e6).toFixed(1) + ' MB';
let before = 0, after = 0;

for (const file of files) {
  const size0 = fs.statSync(file).size;
  const doc = await io.read(file);
  let changed = 0;
  for (const tex of doc.getRoot().listTextures()) {
    if (tex.getMimeType() !== 'image/png') continue;
    const png = Buffer.from(tex.getImage());
    const webp = await sharp(png).webp({ lossless: true, exact: true, effort: 6 }).toBuffer();
    if (webp.length >= png.length) continue;
    if (!(await pixels(png)).equals(await pixels(webp))) {
      console.warn(`  ${file}: ${tex.getName() || tex.getURI()} would change pixels, kept as PNG`);
      continue;
    }
    tex.setImage(new Uint8Array(webp)).setMimeType('image/webp');
    if (tex.getURI()) tex.setURI(tex.getURI().replace(/\.png$/i, '.webp'));
    changed++;
  }
  if (changed) {
    doc.createExtension(EXTTextureWebP).setRequired(true);
    await io.write(file, doc);
  }
  const size1 = fs.statSync(file).size;
  before += size0;
  after += size1;
  if (changed) console.log(`${file}: ${changed} PNG -> WebP, ${MB(size0)} -> ${MB(size1)}`);
}
console.log(`total ${MB(before)} -> ${MB(after)}`);
