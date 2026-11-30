import type { SVGProps } from 'react'

export type IconName = 'upload' | 'deals' | 'alert' | 'report' | 'check' | 'clock' | 'close' | 'database' | 'download' | 'search' | 'chevron' | 'menu' | 'link' | 'refresh'

const paths: Record<IconName, React.ReactNode> = {
  upload: <><path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5"/><path d="M5 15v4h14v-4"/></>,
  deals: <><path d="M4 7h16v12H4z"/><path d="M8 7V4h8v3M4 11h16M10 14h4"/></>,
  alert: <><path d="M12 3 2.8 20h18.4L12 3Z"/><path d="M12 9v4m0 3.4v.1"/></>,
  report: <><path d="M5 3h14v18H5z"/><path d="M9 16v-3m3 3V8m3 8v-5"/></>,
  check: <path d="m5 12 4 4L19 6"/>,
  clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
  close: <path d="m6 6 12 12M18 6 6 18"/>,
  database: <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7"/></>,
  download: <><path d="M12 4v11m0 0 4-4m-4 4-4-4"/><path d="M5 20h14"/></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/></>,
  chevron: <path d="m9 6 6 6-6 6"/>,
  menu: <path d="M4 7h16M4 12h16M4 17h16"/>,
  link: <><path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.2 1.2"/><path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1.2-1.2"/></>,
  refresh: <><path d="M20 7v5h-5"/><path d="M18.5 9A7 7 0 1 0 19 16"/></>,
}

export function Icon({ name, ...props }: SVGProps<SVGSVGElement> & { name: IconName }) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>{paths[name]}</svg>
}
