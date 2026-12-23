import { useId, useState } from "react";
import type { Point } from "./types";

export const number = (value: number, digits = 2) =>
  value.toLocaleString("pt-BR", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
export const percent = (value: number) => number(value * 100) + "%";
export const day = (value: string) =>
  value.slice(0, 10).split("-").reverse().join("/");
export const money = (value: number) => "R$ " + number(value);

type Series = {
  label: string;
  points: Point[];
  color: string;
  dashed?: boolean;
};

export function Chart({
  series,
  label,
  format = number,
  bars = false,
}: {
  series: Series[];
  label: string;
  format?: (value: number) => string;
  bars?: boolean;
}) {
  const id = useId();
  const [cursor, setCursor] = useState<number | null>(null);
  const first = series[0].points;
  if (!first.length) return <p>Sem dados para exibir.</p>;
  const values = series.flatMap((item) =>
    item.points.map((point) => point.value),
  );
  const minimum = bars ? 0 : Math.min(...values);
  const maximum = Math.max(...values);
  const spread = maximum - minimum || 1;
  const bottom = 170,
    top = 15,
    left = 92,
    right = 765;
  const x = (index: number) =>
    left + ((right - left) * index) / Math.max(1, first.length - 1);
  const y = (value: number) =>
    bottom - ((bottom - top) * (value - minimum)) / spread;
  const index = Math.min(cursor ?? first.length - 1, first.length - 1);
  return (
    <figure className="chart">
      <svg
        viewBox="0 0 790 210"
        role="img"
        aria-labelledby={id}
        onPointerMove={(event) => {
          const bounds = event.currentTarget.getBoundingClientRect();
          const px = ((event.clientX - bounds.left) * 790) / bounds.width;
          setCursor(
            Math.max(
              0,
              Math.min(
                first.length - 1,
                Math.round(((px - left) / (right - left)) * (first.length - 1)),
              ),
            ),
          );
        }}
      >
        <title id={id}>{label}</title>
        {[0, 1, 2, 3, 4].map((tick) => {
          const value = minimum + (spread * tick) / 4;
          return (
            <g key={tick}>
              <line
                x1={left}
                x2={right}
                y1={y(value)}
                y2={y(value)}
                className="grid"
              />
              <text x={left - 10} y={y(value) + 4} textAnchor="end">
                {format(value)}
              </text>
            </g>
          );
        })}
        {series.map((item) =>
          bars ? (
            <g key={item.label}>
              {item.points.map((point, i) => (
                <rect
                  key={point.date}
                  x={x(i)}
                  y={y(point.value)}
                  width={Math.max(1, Math.min(10, 560 / first.length))}
                  height={bottom - y(point.value)}
                  fill={item.color}
                />
              ))}
            </g>
          ) : (
            <polyline
              key={item.label}
              points={item.points
                .map((point, i) => x(i) + "," + y(point.value))
                .join(" ")}
              fill="none"
              stroke={item.color}
              strokeWidth="2.5"
              strokeDasharray={item.dashed ? "6 5" : undefined}
            />
          ),
        )}
        <line
          x1={x(index)}
          x2={x(index)}
          y1={top}
          y2={bottom}
          className="cursor"
        />
        <text x={left} y="195">
          {day(first[0].date)}
        </text>
        <text x={right} y="195" textAnchor="end">
          {day(first.at(-1)!.date)}
        </text>
      </svg>
      <figcaption>
        <label htmlFor={id + "-range"}>
          Pregão: <strong>{day(first[index].date)}</strong>
        </label>
        <input
          id={id + "-range"}
          type="range"
          min={0}
          max={first.length - 1}
          value={index}
          onChange={(event) => setCursor(Number(event.target.value))}
        />
        <ul className="legend">
          {series.map((item) => (
            <li key={item.label}>
              <span style={{ color: item.color }}>
                {item.dashed ? "╌" : "━"}
              </span>{" "}
              {item.label}: <strong>{format(item.points[index].value)}</strong>
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}
