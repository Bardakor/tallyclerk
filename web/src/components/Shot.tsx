import type { ReactNode } from 'react'

/** Every recorded screen is 1280 by 800. */
export const SCREEN = { width: 1280, height: 800 }

/** The part of a screen to show, in screen pixels. */
export type Crop = { x: number; y: number; w: number; h: number }

export const pct = (value: number, of: number) => `${(value / of) * 100}%`

/** A real recorded screen, cut down to the part that matters, with one mark on it and a caption under it. */
export function Shot({
  title,
  src,
  alt,
  crop,
  caption,
  mark,
}: {
  title?: string
  src: string
  alt: string
  crop: Crop
  caption: ReactNode
  mark?: ReactNode
}) {
  return (
    <figure className="min-w-0">
      {title && <h3 className="mb-3 text-lg">{title}</h3>}
      <div
        className="border-ink relative overflow-hidden rounded-control border-2"
        style={{ aspectRatio: `${crop.w} / ${crop.h}` }}
      >
        <img
          src={src}
          alt={alt}
          width={SCREEN.width}
          height={SCREEN.height}
          loading="lazy"
          className="absolute max-w-none"
          style={{
            width: pct(SCREEN.width, crop.w),
            left: pct(-crop.x, crop.w),
            top: pct(-crop.y, crop.h),
          }}
        />
        {mark && <span aria-hidden="true">{mark}</span>}
      </div>
      <figcaption className="mt-3 max-w-[60ch] text-sm">{caption}</figcaption>
    </figure>
  )
}
