import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { type Coming, onDay, onDayShort, usd, usd0 } from "./data";

const LAST = 30;
const TOP = 14;
const BOTTOM = 26;
const HEIGHT = 190;
const LEFT = 46;
const RIGHT = 8;

/** For people who asked their device for less motion. */
export const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const watch = new ResizeObserver(([entry]) => setWidth(Math.floor(entry!.contentRect.width)));
    watch.observe(ref.current!);
    return () => watch.disconnect();
  }, []);
  return [ref, width] as const;
}

/** Round numbers for the money axis, always with zero among them. */
function ticksFor(low: number, high: number): number[] {
  const span = (high - Math.min(0, low)) / 100;
  const step = [250, 500, 1000, 2000, 2500, 5000, 10000, 20000].find((s) => span / s <= 3.2) ?? 50000;
  const out = [];
  for (let v = 0; v <= high / 100; v += step) out.push(v * 100);
  return out;
}

/** Checking, day by day. The line steps because money lands and leaves on a day, not in between. */
export function Month({ days, without, events, play, onEnd }: {
  days: number[]; without?: number[]; events: Coming[]; play: boolean; onEnd?: () => void;
}) {
  const [box, width] = useWidth();
  const [upTo, setUpTo] = useState(play ? 0 : LAST);
  const [picked, setPicked] = useState<number | null>(null);
  const ended = useRef(onEnd);
  ended.current = onEnd;
  const firstBad = days.findIndex((c) => c < 0);

  useEffect(() => {
    if (!play) return void setUpTo(LAST);
    if (calm()) {
      setUpTo(LAST);
      ended.current?.();
      return;
    }
    let day = 0;
    let timer = 0;
    const tick = () => {
      day += 1;
      setUpTo(day);
      if (day >= LAST) return void ended.current?.();
      const big = events.some((e) => e.day === day && !e.shop && Math.abs(e.cents) >= 200_00);
      timer = window.setTimeout(tick, day === firstBad ? 1100 : big ? 260 : 55);
    };
    setUpTo(0);
    timer = window.setTimeout(tick, 500);
    return () => window.clearTimeout(timer);
    // Runs once for each plan that gets played.
  }, [play, days]);

  const low = Math.min(0, ...days, ...(without ?? []));
  const high = Math.max(...days, ...(without ?? []), 100_00);
  const pad = (high - low) * 0.06;
  const x = (day: number) => LEFT + (day / LAST) * (width - LEFT - RIGHT);
  const y = (cents: number) => TOP + ((high + pad - cents) / (high - low + pad * 2)) * (HEIGHT - TOP - BOTTOM);
  const steps = (values: number[], to: number) =>
    values.slice(0, to + 1).map((c, d) => (d ? `H${x(d).toFixed(1)}V${y(c).toFixed(1)}` : `M${LEFT} ${y(c).toFixed(1)}`)).join("");
  const line = steps(days, upTo);
  const zero = y(0);
  // Once the month is over, rest on the day that matters.
  const worst = firstBad >= 0 ? firstBad : days.indexOf(Math.min(...days));
  const now = picked ?? (upTo === LAST ? worst : upTo);
  const at = days[now]!;
  const pick = (clientX: number, rect: DOMRect) => {
    if (upTo === LAST) setPicked(Math.max(0, Math.min(LAST, Math.round(((clientX - rect.left - LEFT) / (width - LEFT - RIGHT)) * LAST))));
  };
  const today = events.filter((e) => e.day === now);
  const shops = today.filter((e) => e.shop);
  const onNow = today.filter((e) => !e.shop).map((e) => ({ text: e.text, cents: e.cents }));
  if (shops.length) onNow.push({ text: "Shopping", cents: shops.reduce((n, e) => n + e.cents, 0) });

  return (
    <div className="month">
      <div className="month-head" aria-live="off">
        <span className="month-day">{onDay(now)}{upTo === LAST && picked === null && firstBad < 0 && ", the lowest day"}</span>
        <span className={at < 0 ? "month-now is-bad" : "month-now"}>{usd(at)}</span>
      </div>
      <div className="month-plot" ref={box}>
        {width > 0 && (
          <svg
            width={width} height={HEIGHT} role="img" tabIndex={0}
            aria-label={`Checking from ${onDay(0)} to ${onDay(LAST)}. ${firstBad >= 0 ? `Below zero on ${onDay(firstBad)}, at ${usd(days[firstBad]!)}.` : "Never below zero."} Every payment is in the list below.`}
            onPointerMove={(e) => pick(e.clientX, e.currentTarget.getBoundingClientRect())}
            onPointerDown={(e) => pick(e.clientX, e.currentTarget.getBoundingClientRect())}
            onPointerLeave={() => setPicked(null)}
            onBlur={() => setPicked(null)}
            onKeyDown={(e) => {
              if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
              e.preventDefault();
              setPicked(Math.max(0, Math.min(LAST, now + (e.key === "ArrowRight" ? 1 : -1))));
            }}
          >
            <defs>
              <clipPath id="above"><rect x="-4" y="0" width={width + 8} height={zero} /></clipPath>
              <clipPath id="below"><rect x="-4" y={zero} width={width + 8} height={HEIGHT} /></clipPath>
            </defs>
            {ticksFor(low, high).filter((v) => v > 0).map((v) => (
              <g key={v}>
                <line className="grid" x1={LEFT} x2={width} y1={y(v)} y2={y(v)} />
                <text className="tick" x={LEFT - 8} y={y(v) + 4} textAnchor="end">{usd0(v)}</text>
              </g>
            ))}
            {without && upTo === LAST && <path className="line-without" d={steps(without, LAST)} />}
            <path className="wash" clipPath="url(#below)" d={`${line}V${zero}H${LEFT}Z`} />
            <line className="zero" x1={LEFT} x2={width} y1={zero} y2={zero} />
            <text className="tick" x={LEFT - 8} y={zero + 4} textAnchor="end">$0</text>
            <path className="line" clipPath="url(#above)" d={line} />
            <path className="line is-bad" clipPath="url(#below)" d={line} />
            {picked !== null && <line className="cross" x1={x(picked)} x2={x(picked)} y1={TOP - 6} y2={HEIGHT - BOTTOM} />}
            <circle className={at < 0 ? "dot is-bad" : "dot"} cx={x(now)} cy={y(at)} r="5" />
            {[0, 10, 20, 30].map((d) => (
              <text key={d} className="tick" x={x(d)} y={HEIGHT - 8} textAnchor={d === 0 ? "start" : d === LAST ? "end" : "middle"}>{onDayShort(d)}</text>
            ))}
          </svg>
        )}
      </div>
      <p className="month-on" aria-hidden={upTo < LAST}>
        {onNow.length ? onNow.map((e) => <span key={e.text + e.cents}>{e.text} <b>{usd(e.cents)}</b></span>) : <span>{upTo === LAST ? "Nothing that day" : "\u00a0"}</span>}
      </p>
      {without && <p className="month-key"><i /> with the plan <i className="is-without" /> if nothing moved</p>}
    </div>
  );
}
