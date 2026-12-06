// Leave room below Vercel's 4.5 MB limit for multipart headers and text fields.
const functionUploadLimit = 4_000_000;
const maxOriginalBytes = 8 * 1024 * 1024;
const maxImagePixels = 20_000_000;
const supported = new Set(['image/jpeg', 'image/png', 'image/webp']);
const prepared = new WeakMap();

async function resize(photo) {
  if (photo.size > maxOriginalBytes) throw new Error('Choose a photo smaller than 8 MB.');
  if (!supported.has(photo.type)) throw new Error('Choose a JPEG, PNG or WebP photo.');

  const bytes = new Uint8Array(await photo.arrayBuffer());
  const data = new DataView(bytes.buffer);
  const tag = (offset) => String.fromCharCode(...bytes.subarray(offset, offset + 4));
  if (photo.type === 'image/png') {
    if (data.getUint32(0) !== 0x89504e47 || data.getUint32(4) !== 0x0d0a1a0a || tag(12) !== 'IHDR') {
      throw new Error('The photo content does not match its declared format.');
    }
    for (let offset = 8; offset + 12 <= bytes.length; offset += 12 + data.getUint32(offset)) {
      if (tag(offset + 4) === 'acTL') throw new Error('Choose a still photo.');
    }
    if (tag(bytes.length - 8) !== 'IEND') throw new Error('The PNG photo is incomplete.');
  } else if (photo.type === 'image/webp') {
    if (tag(0) !== 'RIFF' || tag(8) !== 'WEBP' || data.getUint32(4, true) + 8 !== bytes.length) {
      throw new Error('The photo content does not match its declared format.');
    }
    if (tag(12) === 'VP8X' && (bytes[20] & 2)) throw new Error('Choose a still photo.');
  } else if (data.getUint16(0) !== 0xffd8 || data.getUint16(bytes.length - 2) !== 0xffd9) {
    throw new Error('The JPEG photo is incomplete or its format does not match.');
  }

  let image;
  try {
    image = await window.createImageBitmap(photo);
  } catch {
    throw new Error('This file could not be decoded as a photo.');
  }
  try {
    const { width, height } = image;
    if (width * height > maxImagePixels || Math.min(width, height) < 32) {
      throw new Error('Photo dimensions must be at least 32 × 32 and at most 20 megapixels.');
    }
    // The API already normalizes evidence to a maximum of 1600 × 1600.
    const scale = Math.min(1, 1600 / Math.max(width, height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const context = canvas.getContext('2d', { alpha: false });
    context.imageSmoothingQuality = 'high';
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const result = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.94));
    if (!result || result.size > functionUploadLimit) throw new Error('Choose a smaller photo.');
    return new window.File([result], photo.name.replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' });
  } finally {
    image.close();
  }
}

export async function preparePhotoUpload(body) {
  if (!import.meta.env.PROD || !(body instanceof FormData)) return body;
  const photo = body.get('photo');
  if (!(photo instanceof window.File) || photo.size <= functionUploadLimit) return body;
  if (!prepared.has(photo)) prepared.set(photo, resize(photo));
  body.set('photo', await prepared.get(photo));
  return body;
}
