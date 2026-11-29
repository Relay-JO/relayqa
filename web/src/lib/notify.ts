/**
 * The one section to the toasts. Pages never call Sonner themselves.
 *
 * Texts come from the catalogs; the caller passes them already translated.
 */
import { toast } from 'sonner'

export const notify = {
  /** Show a success toast: an action worked and the page does not show it plainly, or it moved you elsewhere. */
  success: (title: string, description?: string) => { toast.success(title, { description }) },
  /** Show an error toast: a request failed for a reason no form field owns (the server is down or broke). */
  error: (title: string, description?: string) => { toast.error(title, { description }) },
}
