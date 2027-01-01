/** Networks a draft can be copied to. Nothing in this app publishes. */
export const NETWORKS = {
  twitter: { name: 'X (Twitter)', limit: 280, url: 'https://x.com/compose/post' },
  linkedin: { name: 'LinkedIn', limit: 3000, url: 'https://www.linkedin.com/feed/' },
  instagram: { name: 'Instagram', limit: 2200, url: 'https://www.instagram.com/' },
}

// X counts every link as 23 characters, and emoji and most non-Latin letters as 2.
const isLight = (c) => c <= 0x10ff || (c >= 0x2000 && c <= 0x200d) || (c >= 0x2010 && c <= 0x201f) || (c >= 0x2032 && c <= 0x2037)

export function postLength(network, text) {
  if (network !== 'twitter') return text.length
  const withoutLinks = text.replace(/https?:\/\/\S+/g, 'x'.repeat(23))
  return [...withoutLinks].reduce((sum, letter) => sum + (isLight(letter.codePointAt(0)) ? 1 : 2), 0)
}
