export const PROFILE_IMAGE_MAX_BYTES = 1024 * 1024;
export const PROFILE_IMAGE_SOURCE_MAX_BYTES = 10 * 1024 * 1024;
export const PROFILE_IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];
const PROFILE_IMAGE_MAX_DIMENSION = 512;

function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("The selected image could not be read."));
    reader.readAsDataURL(file);
  });
}

function loadImage(dataUrl) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("The selected image could not be opened."));
    image.src = dataUrl;
  });
}

function dataUrlBytes(dataUrl) {
  const payload = String(dataUrl || "").split(",", 2)[1] || "";
  return Math.floor(payload.length * 3 / 4);
}

export async function readProfileImage(file) {
  if (!file || !PROFILE_IMAGE_TYPES.includes(file.type)) {
    throw new Error("Choose a PNG, JPG or WebP image.");
  }
  if (file.size > PROFILE_IMAGE_SOURCE_MAX_BYTES) {
    throw new Error("Profile photo must be smaller than 10 MB.");
  }

  const original = await readAsDataUrl(file);
  const image = await loadImage(original);
  if (file.size <= PROFILE_IMAGE_MAX_BYTES && image.naturalWidth <= PROFILE_IMAGE_MAX_DIMENSION && image.naturalHeight <= PROFILE_IMAGE_MAX_DIMENSION) {
    return original;
  }

  const scale = Math.min(1, PROFILE_IMAGE_MAX_DIMENSION / Math.max(image.naturalWidth, image.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
  const context = canvas.getContext("2d");
  if (!context) throw new Error("The selected image could not be resized.");
  context.drawImage(image, 0, 0, canvas.width, canvas.height);

  for (const quality of [0.88, 0.76, 0.64, 0.52]) {
    const resized = canvas.toDataURL("image/webp", quality);
    if (dataUrlBytes(resized) <= PROFILE_IMAGE_MAX_BYTES) return resized;
  }
  throw new Error("The selected image could not be reduced below 1 MB.");
}
