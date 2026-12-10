// The left rail's destinations, shared by every screen that draws a rail. `match` lists the
// route prefixes that mark an item as the current one.
export const RAIL = [
  { label: "Explore", to: "/map", match: ["/map"], icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><circle cx={11} cy={11} r={9} /><ellipse cx={11} cy={11} rx={4} ry={9} /><line x1={2} y1={11} x2={20} y2={11} /></svg> },
  { label: "Investigate", to: "/explore/blind-spots", match: ["/explore", "/investigations"], icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><circle cx={9.5} cy={9.5} r={6} /><line x1={14} y1={14} x2={19} y2={19} /></svg> },
  { label: "Contribute", to: "/perspectives", match: ["/perspectives", "/proposals"], icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><line x1={11} y1={4} x2={11} y2={18} /><line x1={4} y1={11} x2={18} y2={11} /></svg> },
  { label: "Stewardship", to: "/review/governance", match: ["/review"], icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><path d="M3 9l8-5 8 5M5 10v6M9 10v6M13 10v6M17 10v6M3 18h16" /></svg> },
  { label: "Learn", to: "/atlas", match: ["/atlas"], icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><path d="M4 4h5a2 2 0 0 1 2 2v12a1 1 0 0 0-1-1H4z" /><path d="M18 4h-5a2 2 0 0 0-2 2v12a1 1 0 0 1 1-1h5z" /></svg> },
];

export const onRail = (path: string, match: string[]) => match.some((m) => path === m || path.startsWith(m + "/"));
