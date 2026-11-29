/**
 * The reply at the open ticket's foot (docs/design-system.md § 9.3): "Your reply", and "— it goes back to
 * the developer" while the ticket needs info; the field takes the button's height and grows with what is written up to
 * 160px; "Send reply" stays level with the field's foot. Pasting an image attaches it.
 */
import { useState } from 'react'

import { useLanguage } from '../../../i18n/language'
import type { Attachment, TicketDetail } from '../../../lib/types'
import { useMentions } from '../lib/useMentions'
import { Icon } from '../../../components/Icon'
import { Thumbs, useImageUpload } from '../../../components/ImagePaste'
import { RefusalNote } from '../../../components/RefusalNote'
import { ReplyField } from './ReplyField'

/**
 * Draw the reply.
 *
 * @param send - sends the reply with its images and the members it mentions; it answers null when it was done, or the
 *   rejection text.
 */
export function TicketReply({ ticket, send }: { ticket: TicketDetail; send: (body: string, images: Attachment[], mentionIds: number[]) => Promise<string | null> }) {
  const { t } = useLanguage()
  const [body, setBody] = useState('')
  const [images, setImages] = useState<Attachment[]>([])
  const [error, setError] = useState<string | null>(null)
  const { onPaste, error: uploadError } = useImageUpload(images, setImages)
  const mentions = useMentions(body, setBody)

  /** Send the reply; on success the field and the images are cleared, and on a refusal they stay. */
  async function submit() {
    const failed = await send(body, images, mentions.ids)
    setError(failed)
    if (failed === null) {
      setBody('')
      setImages([])
    }
  }

  return (
    <div className="ticket-reply">
      <span className="field-label">{t('ticket.yourReply')}{ticket.status === 'needs_info' ? ` ${t('ticket.replyReturns')}` : ''}</span>
      <Thumbs attachments={images} />
      <RefusalNote box message={error ?? uploadError} />
      <ReplyField label={t('ticket.yourReply')} value={body} onChange={setBody} onPaste={onPaste} placeholder={t('ticket.replyPlaceholder')}
        onKeyDown={mentions.onKeyDown} onSelect={mentions.onSelect}
        button={(
          <button type="button" className="btn primary" disabled={!body.trim() && !images.length} onClick={() => void submit()}>
            <Icon name="ti-send" />{t('ticket.send')}
          </button>
        )}>
        {mentions.list}
      </ReplyField>
    </div>
  )
}
