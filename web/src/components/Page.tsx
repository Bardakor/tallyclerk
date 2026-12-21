import { type ComponentProps, type ReactNode, useEffect } from 'react'
import { Link } from 'react-router'

export function Page({
  title,
  intro,
  children,
}: {
  title: string
  intro?: ReactNode
  children: ReactNode
}) {
  useTitle(title)
  return (
    <div className="mx-auto max-w-7xl px-5 py-10 sm:px-8 sm:py-14">
      <h1 className="max-w-[22ch] text-2xl">{title}</h1>
      {intro && <p className="text-soft mt-4 max-w-[62ch] text-lg">{intro}</p>}
      <div className="mt-10">{children}</div>
    </div>
  )
}

export function useTitle(title: string) {
  useEffect(() => {
    document.title = `${title} | Tallyclerk`
  }, [title])
}

const BUTTON =
  'inline-flex min-h-12 cursor-pointer items-center justify-center rounded-control px-6 font-bold transition-transform active:translate-y-px disabled:cursor-default disabled:opacity-50'
const KIND = {
  strong: 'bg-ink text-ground',
  yellow: 'on-yellow',
  quiet: 'border-2 border-ink',
}

type Kind = { kind?: keyof typeof KIND }

export function Button({ kind = 'strong', className = '', ...rest }: ComponentProps<'button'> & Kind) {
  return <button type="button" className={`${BUTTON} ${KIND[kind]} ${className}`} {...rest} />
}

export function ButtonLink({
  kind = 'strong',
  className = '',
  ...rest
}: ComponentProps<typeof Link> & Kind) {
  return <Link className={`${BUTTON} ${KIND[kind]} ${className}`} {...rest} />
}

export function Problem({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="border-bad max-w-[62ch] rounded-control border-2 px-4 py-3">
      <p>{message}</p>
      {retry && (
        <button type="button" className="link mt-2 cursor-pointer font-semibold" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  )
}
