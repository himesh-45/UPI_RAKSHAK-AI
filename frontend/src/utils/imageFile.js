// Checks a screenshot before it is uploaded, so the user gets a clear message at once.
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ['image/png', 'image/jpeg', 'image/jpg', 'image/webp'];
const ALLOWED_EXTENSIONS = /\.(png|jpe?g|webp)$/i;

// Returns a plain-language problem, or '' when the file can be uploaded.
export function imageProblem(file) {
  if (!file) return 'Choose a screenshot first.';
  // Some phones send an empty type; fall back to the file name. The server checks the real content.
  const typeOk = ALLOWED_TYPES.includes((file.type || '').toLowerCase()) || (!file.type && ALLOWED_EXTENSIONS.test(file.name || ''));
  if (!typeOk) return `"${file.name || 'This file'}" is not a supported image. Upload a PNG, JPG or WEBP screenshot.`;
  if (file.size === 0) return 'This file is empty. Choose another screenshot.';
  if (file.size > MAX_IMAGE_BYTES) return `This image is ${(file.size / 1048576).toFixed(1)} MB. The limit is 5 MB, so take a smaller screenshot.`;
  return '';
}
