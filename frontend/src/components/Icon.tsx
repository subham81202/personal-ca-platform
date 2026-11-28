const paths = {
  returns: "M3 10h18v10H3z M6 10V5h12v5 M9 5V3h6v2 M9 14h6",
  tax: "M5 3h14v18H5z M8 7h8 M8 11h1m3 0h1m3 0h.1 M8 15h1m3 0h1m3 0h.1",
  accounting: "M3 6h18v13H3z M3 10h18 M7 15h3",
  documents: "M3 6h7l2 2h9v12H3z M5 6V4h12v4",
  assistant: "M20 12v5H9l-5 4V6h9 M17 2l1.4 3.5L22 7l-3.6 1.5L17 12l-1.4-3.5L12 7l3.6-1.5z",
  calendar: "M3 6h18v15H3z M7 3v5m10-5v5 M3 11h18 M7 15h2m3 0h2",
  file: "M6 3h8l4 4v14H6z M14 3v5h4 M9 12h6m-6 4h5",
  shield: "M12 3l8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6z M8.5 12l2.5 2.5 4.5-5",
  menu: "M3 6h18M3 12h18M3 18h18", arrow: "M5 12h14m-6-6 6 6-6 6",
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
};
export function Icon({ name }: { name: keyof typeof paths }) {
  return <svg aria-hidden="true" className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round"><path d={paths[name]} /></svg>;
}
