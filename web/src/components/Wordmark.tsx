/**
 * The product's name, drawn as its wordmark: the first part plain, the second in the accent, left to right in both
 * languages (a name is not translated). `src/lib/product.json` holds the two parts; the server reads the same file.
 */
import product from '../lib/product.json'

/** The name in one piece, for a title or a notification. */
export const PRODUCT_NAME = `${product.first}${product.second}`

/** Draw the wordmark in the style of `className`: the bar's logo, or the sign-in card's, which is a block on its own line (`as`). */
export function Wordmark({ className, as: Tag = 'span' }: { className: string; as?: 'span' | 'div' }) {
  return <Tag className={className} dir="ltr">{product.first}<span>{product.second}</span></Tag>
}
