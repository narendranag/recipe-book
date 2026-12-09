// A public file's URL, percent-encoded once. Some thumbnails have Devanagari names, and React puts
// image URLs into a `Link: rel=preload` response header, which must be ASCII: a raw name makes
// vinext's prerender of `/` throw. decodeURI first, so an already-encoded path isn't encoded twice;
// a path with a stray `%` (which decodeURI rejects) is encoded as it stands.
export function assetUrl(path: string): string {
  try {
    return encodeURI(decodeURI(path));
  } catch {
    return encodeURI(path);
  }
}
