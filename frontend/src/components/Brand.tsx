import { Link } from 'react-router'

interface Props {
  light?: boolean
  /** Inside a decorative area: not a link, so it can't take keyboard focus there. */
  decorative?: boolean
}

export function Brand({ light = false, decorative = false }: Props) {
  const className = `brand${light ? ' light' : ''}`
  const content = (
    <>
      <span className="brand-mark" aria-hidden="true">
        S<span>0</span>
      </span>
      <span className="brand-name">
        slotzero<span className="brand-dot">.</span>
        <small>APPOINTMENTS, IN SYNC</small>
      </span>
    </>
  )
  return decorative ? (
    <span className={className}>{content}</span>
  ) : (
    <Link className={className} to="/">
      {content}
    </Link>
  )
}
