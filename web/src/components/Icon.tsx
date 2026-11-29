/**
 * The one icon of the pages (docs/design-system.md § 5.1), from the Tabler icon font.
 *
 * The font draws a glyph as a character, which a screen reader would say before the words beside it, so an icon is
 * always hidden from it.
 */

/**
 * Draw an icon.
 *
 * @param name - the Tabler icon's class (`ti-lock`); base.css flips a direction icon by it in a left-to-right page.
 * @param className - the classes the call site adds.
 * @param label - what the icon says where no word beside it says it: words the screen does not draw, for a screen
 *   reader alone. They stand beside the icon, not around it: a box around it would move it in its line.
 */
export function Icon({ name, className, label }: { name: string; className?: string; label?: string }) {
  return (
    <>
      <i className={className ? `ti ${name} ${className}` : `ti ${name}`} aria-hidden="true" />
      {label && <span className="sr-only">{label}</span>}
    </>
  )
}
