/** The reports' charts (design-system.md § 9.4): every label is printed, with no hover. A ticket that needs a chart adds it here. */
import type { CSSProperties, ReactNode } from 'react'

/** One label of an axis: its lines, none of them hidden. */
export function AxisLabel({ lines }: { lines: ReactNode[] }) {
  return <div className="report-ax">{lines.map((line, i) => <small key={i}>{line}</small>)}</div>
}

/** One part of a stacked bar: its value and its colour. */
export interface BarPart { value: number; colour: string }

/** Stacked bars, one a label; `description` is what a screen reader says of each bar's column. */
export function StackBars({ bars, height }: {
  bars: { key: string | number; parts: BarPart[]; label: ReactNode[]; description: string }[]
  height: number
}) {
  const most = Math.max(1, ...bars.map((b) => b.parts.reduce((sum, p) => sum + p.value, 0)))
  return (
    <div className="report-bars" style={{ height }}>
      {bars.map((bar) => (
        <div className="report-bar" key={bar.key}>
          <div className="col" role="img" aria-label={bar.description}>{bar.parts.map((p, i) => (
            <span key={i} style={{ '--part': p.colour, height: `${(p.value / most) * 100}%` } as CSSProperties} />
          ))}</div>
          <AxisLabel lines={bar.label} />
        </div>
      ))}
    </div>
  )
}

/** The chart's colours, named. */
export function ChartLegend({ legend }: { legend: { label: string; colour: string }[] }) {
  return (
    <div className="report-legend">
      {legend.map((named) => <span key={named.label}><i style={{ '--part': named.colour } as CSSProperties} />{named.label}</span>)}
    </div>
  )
}

/** Two bars a label, side by side (design-system.md § 9.4): `a` and `b` are the two series, named in the legend under the chart. */
export function PairBars({ a, b, labels, colourA, colourB, nameA, nameB }: {
  a: number[]
  b: number[]
  labels: string[]
  colourA: string
  colourB: string
  nameA: string
  nameB: string
}) {
  const most = Math.max(1, ...a, ...b)
  return (
    <>
      <div className="report-bars report-pairs">
        {labels.map((label, i) => (
          <div className="report-bar" key={label}>
            <div className="pair" role="img" aria-label={`${label} · ${nameA} ${a[i]} · ${nameB} ${b[i]}`}>
              <span style={{ '--part': colourA, height: `${(a[i] / most) * 100}%` } as CSSProperties} />
              <span style={{ '--part': colourB, height: `${(b[i] / most) * 100}%` } as CSSProperties} />
            </div>
            <AxisLabel lines={[label]} />
          </div>
        ))}
      </div>
      <ChartLegend legend={[{ label: nameA, colour: colourA }, { label: nameB, colour: colourB }]} />
    </>
  )
}

/** The line chart's drawing box, its side margin and its top and bottom margins, in its own units. */
const LINE = { width: 520, height: 150, side: 40, top: 12, bottom: 8 }

/**
 * A line through the values that exist, one point a label; a missing value has no point.
 *
 * The points are placed from the start side, and the chart is mirrored in a right-to-left page (`reports.css`), so the
 * first label stands at the page's start, under its point.
 */
export function LineChart({ values, labels, unit }: { values: (number | null)[]; labels: string[]; unit: string }) {
  const known = values.filter((v): v is number => v !== null)
  const low = Math.min(...known) - 8
  const high = Math.max(...known) + 4
  const step = (LINE.width - 2 * LINE.side) / Math.max(1, values.length - 1)
  const x = (i: number) => LINE.side + i * step
  const y = (v: number) => LINE.top + ((high - v) / (high - low)) * (LINE.height - LINE.top - LINE.bottom)
  const points = values.flatMap((v, i) => (v === null ? [] : [{ v, i }]))
  const grid = known.length ? [low + (high - low) * 0.25, low + (high - low) * 0.75] : []
  // the labels' row: a cell a point, as wide as a step, the first centred under the first point
  const edge = ((LINE.side - step / 2) / LINE.width) * 100
  return (
    <>
      <div className="report-line">
        <svg viewBox={`0 0 ${LINE.width} ${LINE.height}`} preserveAspectRatio="none" aria-hidden>
          {grid.map((v) => <line key={v} x1={0} x2={LINE.width} y1={y(v)} y2={y(v)} vectorEffect="non-scaling-stroke" />)}
          <polyline points={points.map((p) => `${x(p.i)},${y(p.v)}`).join(' ')} vectorEffect="non-scaling-stroke" />
          {points.map((p) => (
            <circle key={p.i} cx={x(p.i)} cy={y(p.v)} r={3}><title>{`${labels[p.i]}: ${p.v}${unit}`}</title></circle>
          ))}
        </svg>
        {grid.map((v) => (
          <small key={v} className="report-yax" style={{ '--y': `${(y(v) / LINE.height) * 100}%` } as CSSProperties}>{Math.round(v)}{unit}</small>
        ))}
      </div>
      <div className="report-xax" style={{ '--edge': `${edge}%` } as CSSProperties}>
        {labels.map((label, i) => (
          <small key={label} aria-label={values[i] === null ? undefined : `${label}: ${values[i]}${unit}`}>{label}</small>
        ))}
      </div>
    </>
  )
}

/** One bar of each part's share, and a legend with each percent. */
export function Share({ parts }: { parts: { label: string; percent: number; colour: string }[] }) {
  return (
    <>
      <div className="report-share" role="img" aria-label={parts.map((p) => `${p.label} ${p.percent}%`).join(' · ')}>
        {parts.filter((p) => p.percent > 0).map((p) => (
          <span key={p.label} style={{ '--part': p.colour, width: `${p.percent}%` } as CSSProperties} />
        ))}
      </div>
      <ChartLegend legend={parts.map((p) => ({ label: `${p.label} ${p.percent}%`, colour: p.colour }))} />
    </>
  )
}

/** A horizontal bar: its label, its length against the longest, and the value it prints. */
export function HBar({ label, value, most, shown }: { label: ReactNode; value: number; most: number; shown: ReactNode }) {
  return (
    <div className="report-hbar">
      <span>{label}</span>
      <div className="tr"><span style={{ width: `${(value / Math.max(1, most)) * 100}%` }} /></div>
      <span className="v">{shown}</span>
    </div>
  )
}
