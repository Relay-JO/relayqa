/**
 * Paste a screenshot (Ctrl+V) or drag it in.
 *
 * It uploads at once and shows as a thumbnail, and the ids are sent with the save. Thumbs shows saved images and
 * enlarges any of them on a click.
 */
import { useState, type ClipboardEvent, type DragEvent } from 'react'

import { useLanguage } from '../i18n/language'
import { useProject } from '../lib/ProjectContext'
import type { Attachment } from '../lib/types'
import { Icon } from './Icon'

/**
 * Return the act of taking images in: `upload` sends the image files in order and adds them to `value`, `onPaste` takes
 * the files of a paste, and `error` is the text of the last upload that failed.
 *
 * The paste area and the reply field both take an image in through it.
 */
export function useImageUpload(value: Attachment[], onChange: (next: Attachment[]) => void) {
  const { api } = useProject()
  const [error, setError] = useState<string | null>(null)

  /** Upload the images one by one and add them. */
  async function upload(files: File[]) {
    setError(null)
    const added: Attachment[] = []
    for (const file of files.filter((f) => f.type.startsWith('image/'))) {
      try {
        added.push(await api.upload(file))
      } catch (e) {
        setError((e as Error).message)
      }
    }
    if (added.length) onChange([...value, ...added])
  }

  /** Take the files of a paste in, and keep the paste from also writing them as text. */
  const onPaste = (e: ClipboardEvent) => {
    const files = Array.from(e.clipboardData.files)
    if (files.length) {
      e.preventDefault()
      void upload(files)
    }
  }
  return { upload, onPaste, error }
}

/** The paste area and the uploaded images. */
export function ImagePaste({ value, onChange }: { value: Attachment[]; onChange: (next: Attachment[]) => void }) {
  const { t } = useLanguage()
  const [active, setActive] = useState(false)
  const { upload, onPaste, error } = useImageUpload(value, onChange)

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setActive(false)
    void upload(Array.from(e.dataTransfer.files))
  }

  return (
    <div onPaste={onPaste}>
      <div className={`drop ${active ? 'active' : ''}`} tabIndex={0} onDragOver={(e) => { e.preventDefault(); setActive(true) }}
        onDragLeave={() => setActive(false)} onDrop={onDrop}>
        <Icon name="ti-clipboard" />{t('image.drop')}
      </div>
      {error && <div className="error-box">{error}</div>}
      <Thumbs attachments={value} />
    </div>
  )
}

/** Image thumbnails that enlarge on a click. */
export function Thumbs({ attachments }: { attachments: Attachment[] }) {
  const { api } = useProject()
  const { t } = useLanguage()
  const [open, setOpen] = useState<string | null>(null)
  if (!attachments.length) return null
  return (
    <>
      <div className="thumbs">
        {attachments.map((a) => (
          <div key={a.id} className="thumb" onClick={() => setOpen(api.attachmentUrl(a))}>
            <img src={api.attachmentUrl(a)} alt={a.original_name ?? t('image.alt')} />
          </div>
        ))}
      </div>
      {open && <div className="lightbox" onClick={() => setOpen(null)}><img src={open} alt="" /></div>}
    </>
  )
}
