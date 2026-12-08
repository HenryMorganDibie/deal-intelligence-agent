// The X card is the same picture as the link preview (./opengraph-image). Next.js versions the image URL by a hash of
// this file, and X keeps an image per URL, so a redesign of the shared card must also change this file (bump the
// revision below) or X keeps showing the old picture. Card revision: 2 (platform overview, live figures only).
export { default, alt, size, contentType } from "./opengraph-image";

export const runtime = "edge";
export const revalidate = 3600;
