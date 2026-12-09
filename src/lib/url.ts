// A public file's URL, percent-encoded once. Some thumbnails have Devanagari names, and React puts
// image URLs into a `Link: rel=preload` response header, which must be ASCII: a raw name makes
// vinext's prerender of `/` throw. decodeURI first, so an already-encoded path isn't encoded twice.
export function assetUrl(path: string): string {
  return encodeURI(decodeURI(path));
}
