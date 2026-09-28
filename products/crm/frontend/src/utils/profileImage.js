export const PROFILE_IMAGE_MAX_BYTES = 1024 * 1024;
export const PROFILE_IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

export function readProfileImage(file) {
  if (!file || !PROFILE_IMAGE_TYPES.includes(file.type)) {
    return Promise.reject(new Error("Choose a PNG, JPG or WebP image."));
  }
  if (file.size > PROFILE_IMAGE_MAX_BYTES) {
    return Promise.reject(new Error("Profile photo must be smaller than 1 MB."));
  }
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("The selected image could not be read."));
    reader.readAsDataURL(file);
  });
}
