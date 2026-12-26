// The X card is the same picture as the link preview (./opengraph-image). Next.js versions the image URL by a hash of
// this file, so a redesign of the shared card must also change this file (bump the revision) or X keeps the old picture.
// Card revision: 1.
export { default, alt, size, contentType } from "./opengraph-image";

export const runtime = "edge";
export const revalidate = 3600;
