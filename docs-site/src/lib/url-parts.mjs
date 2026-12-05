const DUMMY_BASE = 'https://example.invalid';

/**
 * Return true when `href` is an external, scheme-prefixed (https:, mailto:, tel:, data:, ...),
 * or protocol-relative (//...) URL.
 *
 * @param {string} href
 * @returns {boolean}
 */
export function isExternalHref(href) {
  return href.startsWith('//') || URL.canParse(href);
}

/**
 * Split a relative or site-relative href into path, query, and fragment parts.
 *
 * Uses WHATWG URL parsing for query/fragment semantics while preserving
 * relative prefixes (`./`, `../`) and non-ASCII characters in `pathname`.
 *
 * @param {string} href
 * @returns {{ pathname: string, search: string, hash: string, suffix: string }}
 */
export function splitHref(href) {
  const parsed = URL.parse(href, DUMMY_BASE);
  const hashIndex = href.indexOf('#');
  const beforeHash = hashIndex === -1 ? href : href.slice(0, hashIndex);
  const queryIndex = beforeHash.indexOf('?');
  const pathname = queryIndex === -1 ? beforeHash : beforeHash.slice(0, queryIndex);
  const search = queryIndex === -1 ? '' : beforeHash.slice(queryIndex);
  const hash = hashIndex === -1 ? '' : href.slice(hashIndex);
  return {
    pathname,
    search: search || parsed?.search || '',
    hash: hash || parsed?.hash || '',
    suffix: search + hash,
  };
}
